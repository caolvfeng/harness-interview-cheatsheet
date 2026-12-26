"""mini_haystack/pipeline.py —— 有向多重图 Pipeline：add_component / connect / run / to_dict / dumps。

对齐真实 haystack 3.6.0 的 ``haystack.core.pipeline.Pipeline``：
- ``connect()`` 会做端口匹配 + 类型兼容检查（``types_are_compatible``），多个候选时按「同名优先」消歧；
- 同一个输入端口连第二个上游时，若它是 ``list[T]`` 会自动提升为延迟变体（lazy variadic）；
- ``run()`` 按就绪队列调度，组件返回的 dict 里每个 key 都必须对应已声明的输出端口；
- 返回 ``{"components": ...}`` 形式的**叶子组件输出**（加上 ``include_outputs_from`` 指定的中间组件）；
- ``to_dict()/from_dict()/dumps()/loads()`` 走 ``{"metadata","max_runs_per_component","components","connections",
  "connection_type_validation"}`` 信封。

mini 的简化（详见 docs/mini_deltas.md）：
- 调度器用静态拓扑序做优先级，不做真实侧「按 visits 动态算优先级 / 阻塞检测」的全套逻辑；
- 不支持 ``SuperComponent``、断点、流式 ``stream()``、``run_async()`` 的并发执行（有 ``run_async`` 的组件仍同步跑 ``run``）；
- 未实现真实侧对未消费输入 / 阻塞组件的逐条错误文案，只保证抛 ``PipelineRuntimeError`` 或
  ``PipelineMaxComponentRuns``。
"""
from __future__ import annotations

import logging
from collections import defaultdict, deque
from typing import Any, Iterator

from .component import (
    EMPTY,
    ComponentMeta,
    InputSocket,
    OutputSocket,
    Sockets,
    _type_name,
    types_are_compatible,
)
from .errors import (
    DeserializationError,
    PipelineConnectError,
    PipelineError,
    PipelineMaxComponentRuns,
    PipelineRuntimeError,
)
from .serialization import component_from_dict, component_to_dict
from .yaml_lite import dump_yaml, load_yaml

_logger = logging.getLogger("mini_haystack.pipeline")

def _parse_connect_string(spec: str) -> tuple[str, str | None]:
    if not isinstance(spec, str):
        raise PipelineConnectError(f"Connection string must be a string, got {spec!r}")
    if spec.count(".") > 1:
        raise PipelineConnectError(f"Invalid connection string '{spec}': only one '.' is allowed.")
    if "." in spec:
        name, socket = spec.split(".", 1)
        if not name or not socket:
            raise PipelineConnectError(f"Invalid connection string '{spec}': empty component or socket name.")
        return name, socket
    return spec, None


class Pipeline:
    def __init__(
        self,
        metadata: dict[str, Any] | None = None,
        max_runs_per_component: int = 100,
        connection_type_validation: bool = True,
    ) -> None:
        if max_runs_per_component < 1:
            raise ValueError("max_runs_per_component must be >= 1")
        self.metadata: dict[str, Any] = dict(metadata) if metadata else {}
        self._max_runs_per_component = max_runs_per_component
        self._connection_type_validation = connection_type_validation
        # nodes: 保序字典 name -> {"instance", "input_sockets", "output_sockets"}
        self._nodes: dict[str, dict[str, Any]] = {}
        # edges: 保序列表，每个元素 {"sender","receiver","from_socket","to_socket","conn_type"}
        self._edges: list[dict[str, Any]] = []
        # 可选的追踪器（mini_haystack.tracing.Tracer）；为 None 时不打点
        self.tracer: Any = None

    def set_tracer(self, tracer: Any) -> None:
        self.tracer = tracer

    # ───────────────────────────── 图操作 ─────────────────────────────

    def add_component(self, name: str, instance: Any) -> "Pipeline":
        if not isinstance(name, str) or not name:
            raise ValueError("Component name must be a non-empty string.")
        if name in self._nodes:
            if self._nodes[name]["instance"] is instance:
                return self  # 同名同实例：no-op（真实行为）
            raise ValueError(f"Component name {name} already exists.")
        if not hasattr(instance, "run") or not hasattr(instance, "__haystack_input__"):
            raise ValueError(
                f"'{type(instance).__name__}' doesn't seem to be a component. Is it decorated with @component?"
            )
        owner = getattr(instance, "__haystack_added_to_pipeline__", None)
        if owner is not None and owner is not self:
            raise PipelineError(
                f"Component '{name}' is already added to another pipeline. "
                "A component instance can only be used in one pipeline at a time."
            )
        instance.__haystack_added_to_pipeline__ = self
        self._nodes[name] = {
            "instance": instance,
            "input_sockets": instance.__haystack_input__,
            "output_sockets": instance.__haystack_output__,
        }
        return self

    def add_components(self, components: dict[str, Any]) -> "Pipeline":
        for name, instance in components.items():
            self.add_component(name, instance)
        return self

    def remove_component(self, name: str) -> Any:
        if name not in self._nodes:
            raise ValueError(f"Component '{name}' not found in the pipeline.")
        instance = self._nodes[name]["instance"]
        self._edges = [e for e in self._edges if e["sender"] != name and e["receiver"] != name]
        del self._nodes[name]
        instance.__haystack_added_to_pipeline__ = None
        return instance

    def get_component(self, name: str) -> Any:
        if name not in self._nodes:
            raise ValueError(f"Component '{name}' not found in the pipeline.")
        return self._nodes[name]["instance"]

    def get_component_name(self, instance: Any) -> str:
        for name, node in self._nodes.items():
            if node["instance"] is instance:
                return name
        raise ValueError("Component not found in the pipeline.")

    def walk(self) -> Iterator[tuple[str, Any]]:
        for name, node in self._nodes.items():
            yield name, node["instance"]

    # ───────────────────────────── connect ─────────────────────────────

    def connect(self, sender: str, receiver: str) -> "Pipeline":
        sender_name, sender_socket_name = _parse_connect_string(sender)
        receiver_name, receiver_socket_name = _parse_connect_string(receiver)
        if sender_name == receiver_name:
            raise PipelineConnectError("Connecting a Component to itself is not supported.")
        if sender_name not in self._nodes:
            raise ValueError(f"Component named {sender_name} not found in the pipeline.")
        if receiver_name not in self._nodes:
            raise ValueError(f"Component named {receiver_name} not found in the pipeline.")
        sender_sockets: Sockets = self._nodes[sender_name]["output_sockets"]
        receiver_sockets: Sockets = self._nodes[receiver_name]["input_sockets"]
        if not sender_sockets:
            raise PipelineConnectError(
                f"'{sender_name}' does not have any output connections. "
                f"Please check that the output types of '{sender_name}.run' are set, "
                f"for example by using the '@component.output_types' decorator."
            )
        if sender_socket_name is not None:
            sender_socket = sender_sockets.get(sender_socket_name)
            if sender_socket is None:
                raise PipelineConnectError(
                    f"'{sender_name}.{sender_socket_name}' does not exist. "
                    f"Output connections of {sender_name} are: "
                    + ", ".join(f"{n} (type {_type_name(s.type)})" for n, s in sender_sockets.items())
                )
        if receiver_socket_name is not None:
            receiver_socket = receiver_sockets.get(receiver_socket_name)
            if receiver_socket is None:
                raise PipelineConnectError(
                    f"'{receiver_name}.{receiver_socket_name}' does not exist. "
                    f"Input connections of {receiver_name} are: "
                    + ", ".join(f"{n} (type {_type_name(s.type)})" for n, s in receiver_sockets.items())
                )
        sender_candidates = [sender_sockets.get(sender_socket_name)] if sender_socket_name else list(sender_sockets.values())
        receiver_candidates = (
            [receiver_sockets.get(receiver_socket_name)] if receiver_socket_name else list(receiver_sockets.values())
        )
        possible: list[tuple[OutputSocket, InputSocket]] = []
        for out_sock in sender_candidates:
            for in_sock in receiver_candidates:
                if not self._connection_type_validation or types_are_compatible(out_sock.type, in_sock.type):
                    possible.append((out_sock, in_sock))
        status = (
            f"{sender_name}.{sender_candidates[0].name} ({_type_name(sender_candidates[0].type)}) "
            f"-> {receiver_name}.{receiver_candidates[0].name} ({_type_name(receiver_candidates[0].type)})"
        )
        if not possible:
            if len(sender_candidates) == 1 and len(receiver_candidates) == 1:
                raise PipelineConnectError(
                    f"Cannot connect '{sender_name}.{sender_candidates[0].name}' with "
                    f"'{receiver_name}.{receiver_candidates[0].name}': their declared input and output types do not match.\n"
                    f"{status}"
                )
            raise PipelineConnectError(
                f"Cannot connect '{sender_name}' with '{receiver_name}': no matching connections available.\n{status}"
            )
        if len(possible) > 1:
            name_matches = [(o, i) for o, i in possible if o.name == i.name]
            if len(name_matches) != 1:
                raise PipelineConnectError(
                    f"Cannot connect '{sender_name}' with '{receiver_name}': more than one connection is possible "
                    "between these components. Please specify the connection name, like: "
                    f"pipeline.connect('{sender_name}.{possible[0][0].name}', "
                    f"'{receiver_name}.{possible[0][1].name}').\n{status}"
                )
            sender_out, receiver_in = name_matches[0]
        else:
            sender_out, receiver_in = possible[0]
        # 已经连过的同一对端口：no-op
        for edge in self._edges:
            if edge["sender"] == sender_name and edge["receiver"] == receiver_name \
                    and edge["from_socket"].name == sender_out.name and edge["to_socket"].name == receiver_in.name:
                return self
        if receiver_in.senders and not receiver_in.is_variadic:
            self._promote_to_variadic(receiver_name, receiver_in)
        sender_out.receivers.append(receiver_name)
        receiver_in.senders.append(sender_name)
        self._edges.append(
            {
                "sender": sender_name,
                "receiver": receiver_name,
                "from_socket": sender_out,
                "to_socket": receiver_in,
                "conn_type": _type_name(sender_out.type),
            }
        )
        return self

    def connect_many(self, connections: list[tuple[str, str]]) -> "Pipeline":
        for sender, receiver in connections:
            self.connect(sender, receiver)
        return self

    def _promote_to_variadic(self, receiver_name: str, socket: InputSocket) -> None:
        """同一输入Socket连第二个上游：仅当它是 list[T] 时提升为延迟变体（真实 _make_socket_auto_variadic 简化版）。"""
        from typing import get_args, get_origin

        if get_origin(socket.type) is not list:
            raise PipelineConnectError(
                f"Input socket '{receiver_name}.{socket.name}' of type {_type_name(socket.type)} "
                "can only accept a single connection."
            )
        args = get_args(socket.type)
        socket.is_variadic = True
        socket.type = args[0] if args else Any
        # 被提升的 socket 在真实侧会标记 "被管线自动提升"，让 run 时按 variadic 处理；mini 直接改标识位

    # ───────────────────────────── 输入/输出端口查询 ─────────────────────────────

    def inputs(self, include_components_with_connected_inputs: bool = False) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for name, node in self._nodes.items():
            entry: dict[str, Any] = {}
            for sname, sock in node["input_sockets"].items():
                if sock.senders and not include_components_with_connected_inputs:
                    continue
                entry[sname] = {
                    "type": _type_name(sock.type),
                    "senders": list(sock.senders),
                    "is_variadic": sock.is_variadic,
                }
            if entry or include_components_with_connected_inputs:
                result[name] = entry
        return result

    def outputs(self, include_components_with_connected_outputs: bool = False) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for name, node in self._nodes.items():
            entry: dict[str, Any] = {}
            for sname, sock in node["output_sockets"].items():
                if sock.receivers and not include_components_with_connected_outputs:
                    continue
                entry[sname] = {"type": _type_name(sock.type), "receivers": list(sock.receivers)}
            if entry or include_components_with_connected_outputs:
                result[name] = entry
        return result

    def __repr__(self) -> str:
        res = "Pipeline\n"
        if self.metadata:
            res += "Metadata\n"
            for k, v in self.metadata.items():
                res += f"  - {k}: {v}\n"
        res += "Components\n"
        for name, node in self._nodes.items():
            res += f"  - {name}: {node['instance'].__class__.__name__}\n"
        res += "Connections\n"
        for edge in self._edges:
            res += (
                f"  - {edge['sender']}.{edge['from_socket'].name} -> "
                f"{edge['receiver']}.{edge['to_socket'].name} ({edge['conn_type']})\n"
            )
        return res

    # ───────────────────────────── 序列化 ─────────────────────────────

    def to_dict(self) -> dict[str, Any]:
        components = {name: component_to_dict(node["instance"], name) for name, node in self._nodes.items()}
        connections = [
            {
                "sender": f"{e['sender']}.{e['from_socket'].name}",
                "receiver": f"{e['receiver']}.{e['to_socket'].name}",
            }
            for e in self._edges
        ]
        return {
            "metadata": dict(self.metadata),
            "max_runs_per_component": self._max_runs_per_component,
            "components": components,
            "connections": connections,
            "connection_type_validation": self._connection_type_validation,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Pipeline":
        if not isinstance(data, dict):
            raise DeserializationError(f"Pipeline deserialization expects a dictionary, got {type(data).__name__}.")
        pipe = cls(
            metadata=data.get("metadata", {}),
            max_runs_per_component=data.get("max_runs_per_component", 100),
            connection_type_validation=data.get("connection_type_validation", True),
        )
        components_data = data.get("components", {})
        if not isinstance(components_data, dict):
            raise DeserializationError("Pipeline 'components' must be a dictionary.")
        for name, comp_data in components_data.items():
            if "type" not in comp_data:
                raise PipelineError(f"Missing 'type' in component '{name}'")
            from .component import component as _component

            type_name = comp_data["type"]
            comp_cls = _component.registry.get(type_name)
            if comp_cls is None:
                # 尝试导入
                from .serialization import _resolve_type

                comp_cls = _resolve_type(type_name)
            if comp_cls is None:
                raise PipelineError(
                    f"Component '{type_name}' (name: '{name}') not imported. Please check that the package is "
                    "installed and the component path is correct."
                )
            instance = component_from_dict(comp_cls, comp_data, name)
            pipe.add_component(name=name, instance=instance)
        for conn in data.get("connections", []):
            if "sender" not in conn:
                raise PipelineError(f"Missing sender in connection: {conn}")
            if "receiver" not in conn:
                raise PipelineError(f"Missing receiver in connection: {conn}")
            pipe.connect(conn["sender"], conn["receiver"])
        return pipe

    def dumps(self) -> str:
        return dump_yaml(self.to_dict())

    @classmethod
    def loads(cls, data: str, *, allowed_modules: list[str] | None = None, unsafe: bool = False) -> "Pipeline":
        # allowed_modules / unsafe 仅为签名对齐真实 3.6.0；mini 不做模块白名单校验
        try:
            parsed = load_yaml(data)
        except DeserializationError:
            raise
        except Exception as e:
            raise DeserializationError("Error while unmarshalling serialized pipeline data.") from e
        return cls.from_dict(parsed)

    def dump(self, fp) -> None:
        fp.write(self.dumps())

    @classmethod
    def load(cls, fp, *, allowed_modules: list[str] | None = None, unsafe: bool = False) -> "Pipeline":
        return cls.loads(fp.read(), allowed_modules=allowed_modules, unsafe=unsafe)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Pipeline):
            return False
        return self.to_dict() == other.to_dict()

    # ───────────────────────────── 生命周期 ─────────────────────────────

    def warm_up(self) -> None:
        for _, node in self._nodes.items():
            instance = node["instance"]
            if hasattr(instance, "warm_up"):
                instance.warm_up()

    def close(self) -> None:
        for _, node in self._nodes.items():
            instance = node["instance"]
            if hasattr(instance, "close"):
                instance.close()

    # ───────────────────────────── 输入归一化 ─────────────────────────────

    def _convert_inputs(self, data: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
        data = data or {}
        out: dict[str, dict[str, Any]] = defaultdict(dict)
        for key, value in data.items():
            if "." in key:
                comp, sock = key.split(".", 1)
                if comp not in self._nodes:
                    raise ValueError(f"Component '{comp}' not found in the pipeline.")
                if sock not in self._nodes[comp]["input_sockets"]:
                    raise ValueError(f"Input '{sock}' not found in component '{comp}'.")
                out[comp][sock] = value
            elif isinstance(value, dict) and (key in self._nodes or not self._nodes):
                if key not in self._nodes:
                    raise ValueError(f"Component '{key}' not found in the pipeline.")
                for sock, val in value.items():
                    if sock not in self._nodes[key]["input_sockets"]:
                        raise ValueError(f"Input '{sock}' not found in component '{key}'.")
                    out[key][sock] = val
            else:
                # 顶层直接给 socket 名：分发给所有「该端口无上游」的组件
                targets = [
                    name for name, node in self._nodes.items()
                    if key in node["input_sockets"] and not node["input_sockets"].get(key).senders
                ]
                if not targets:
                    raise ValueError(
                        f"Pipeline run input '{key}' does not match any component input socket "
                        "(or is already connected from another component)."
                    )
                for name in targets:
                    out[name][key] = value
        return dict(out)

    # ───────────────────────────── 调度 ─────────────────────────────

    def _topological_rank(self) -> dict[str, int]:
        """Kahn 拓扑序（环上的节点排到最后，按插入顺序）。"""
        names = list(self._nodes.keys())
        adjacency: dict[str, list[str]] = {n: [] for n in names}
        indegree: dict[str, int] = {n: 0 for n in names}
        seen_pairs: set[tuple[str, str]] = set()
        for edge in self._edges:
            pair = (edge["sender"], edge["receiver"])
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            adjacency[edge["sender"]].append(edge["receiver"])
            indegree[edge["receiver"]] += 1
        queue = deque([n for n in names if indegree[n] == 0])
        order: list[str] = []
        while queue:
            n = queue.popleft()
            order.append(n)
            for m in adjacency[n]:
                indegree[m] -= 1
                if indegree[m] == 0:
                    queue.append(m)
        remaining = [n for n in names if n not in order]
        order.extend(remaining)
        return {n: i for i, n in enumerate(order)}

    def run(
        self,
        data: dict[str, Any] | None = None,
        include_outputs_from: set[str] | list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        if self.tracer is not None:
            with self.tracer.span(
                "haystack.pipeline.run",
                {"haystack.pipeline.max_runs_per_component": self._max_runs_per_component},
            ):
                return self._run_impl(data, include_outputs_from)
        return self._run_impl(data, include_outputs_from)

    def _run_impl(
        self,
        data: dict[str, Any] | None = None,
        include_outputs_from: set[str] | list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        if not self._nodes:
            raise PipelineRuntimeError("Pipeline is empty: add at least one component before running.")
        include = set(include_outputs_from or ())
        unknown = include - set(self._nodes)
        if unknown:
            raise ValueError(f"include_outputs_from contains unknown component names: {sorted(unknown)}")
        provided = self._convert_inputs(data)
        pending: dict[str, dict[str, list[Any]]] = defaultdict(lambda: defaultdict(list))
        for comp, sock_map in provided.items():
            for sock, value in sock_map.items():
                socket = self._nodes[comp]["input_sockets"].get(sock)
                if socket.senders:
                    raise ValueError(
                        f"Input '{comp}.{sock}' is already connected to {socket.senders} and cannot be "
                        "set directly in Pipeline.run()."
                    )
                pending[comp][sock].append(value)

        rank = self._topological_rank()
        insertion = {name: i for i, name in enumerate(self._nodes)}
        visits: dict[str, int] = defaultdict(int)
        results: dict[str, dict[str, Any]] = {}
        # 叶子 = 至少有一个输出端口没有任何下游（真实侧按 socket 级判定，如 MockTextEmbedder.meta 未连线 → 仍是叶子）
        leaf_names = {
            name for name, node in self._nodes.items()
            if any(not s.receivers for s in node["output_sockets"].values())
        }

        def is_ready(name: str) -> bool:
            node = self._nodes[name]
            sockets: Sockets = node["input_sockets"]
            if not sockets:
                return True
            for sname, sock in sockets.items():
                vals = pending[name].get(sname)
                if vals:
                    return True
                if sock.is_variadic:
                    continue
                if sock.default_value is not EMPTY:
                    continue
                return False
            # 所有必填端口都满足（可能全部走默认值）
            return any(
                pending[name].get(sname) or sock.default_value is not EMPTY
                for sname, sock in sockets.items()
            )

        queue: list[str] = [n for n in self._nodes if is_ready(n)]
        queued: set[str] = set(queue)
        ran_any = False
        while queue:
            # 优先级：拓扑序靠前优先；同序按加入流水线的顺序
            queue.sort(key=lambda n: (rank[n], insertion[n]))
            name = queue.pop(0)
            queued.discard(name)
            if not is_ready(name):
                continue
            visits[name] += 1
            if visits[name] > self._max_runs_per_component:
                raise PipelineMaxComponentRuns(
                    f"Maximum run count {self._max_runs_per_component} reached for the following components: "
                    f"{{'{name}'}}"
                )
            node = self._nodes[name]
            sockets = node["input_sockets"]
            kwargs: dict[str, Any] = {}
            for sname, sock in sockets.items():
                vals = pending[name].get(sname) or []
                if sock.is_variadic:
                    if vals:
                        if sock.is_greedy:
                            kwargs[sname] = [vals.pop(0)]
                            if vals:
                                pending[name][sname] = vals
                            else:
                                pending[name].pop(sname, None)
                        else:
                            kwargs[sname] = vals
                            pending[name].pop(sname, None)
                    elif sock.default_value is not EMPTY:
                        kwargs[sname] = sock.default_value
                else:
                    if vals:
                        kwargs[sname] = vals.pop()
                        pending[name].pop(sname, None)
                    elif sock.default_value is not EMPTY:
                        kwargs[sname] = sock.default_value
                    # 既没上游值也没默认值：不传（组件自己会因缺参报 TypeError）
            try:
                if self.tracer is not None:
                    with self.tracer.span(
                        "haystack.component.run",
                        {"haystack.component.name": name, "haystack.component.type": type(node["instance"]).__name__},
                    ) as _span:
                        out = node["instance"].run(**kwargs)
                else:
                    out = node["instance"].run(**kwargs)
            except Exception as e:
                raise PipelineRuntimeError(
                    f"Error in component '{name}' ({type(node['instance']).__name__}).\n{e}"
                ) from e
            ran_any = True
            if not isinstance(out, dict):
                raise PipelineRuntimeError(
                    f"Component '{name}' returned {type(out).__name__}, but Pipeline.run() requires a dict."
                )
            # 与真实 3.6.0 一致：未声明的输出键只告警并「不传给下游」，但仍保留在该组件的叶子输出里
            extra_keys = {k for k in out if k not in node["output_sockets"]}
            if extra_keys:
                _logger.warning(
                    "Component '%s' (type: %s) returned output keys %s that are not declared in its output types. "
                    "These keys will be ignored and not passed to downstream components. Make sure the component's "
                    "output keys match its declared @component.output_types.",
                    name, type(node["instance"]).__name__, extra_keys,
                )
            if name in leaf_names or name in include:
                results[name] = out
            for key, value in out.items():
                if key not in node["output_sockets"]:
                    continue
                for edge in self._edges:
                    if edge["sender"] == name and edge["from_socket"].name == key:
                        receiver = edge["receiver"]
                        receiver_sock = edge["to_socket"].name
                        pending[receiver][receiver_sock].append(value)
                        if is_ready(receiver) and receiver not in queued:
                            queue.append(receiver)
                            queued.add(receiver)
        if not ran_any:
            blocked = [
                n for n, node in self._nodes.items()
                if any(
                    not pending[n].get(s) and sock.default_value is EMPTY and not sock.is_variadic
                    for s, sock in node["input_sockets"].items()
                )
            ]
            raise PipelineRuntimeError(
                "Pipeline didn't run any component: no component had all its mandatory inputs satisfied. "
                f"Possibly blocked components: {blocked}"
            )
        leftover = {
            comp: {s: len(v) for s, v in smap.items() if v}
            for comp, smap in pending.items()
        }
        leftover = {c: s for c, s in leftover.items() if s}
        if leftover:
            raise PipelineRuntimeError(
                f"Pipeline run finished but some inputs were not consumed: {leftover}"
            )
        return results

    async def run_async(
        self,
        data: dict[str, Any] | None = None,
        include_outputs_from: set[str] | list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """异步入口：mini 侧直接同步执行 ``run``（真实侧是真并发调度）。"""
        return self.run(data, include_outputs_from)