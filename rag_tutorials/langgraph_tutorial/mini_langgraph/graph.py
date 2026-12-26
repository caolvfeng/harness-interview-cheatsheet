# -*- coding: utf-8 -*-
"""mini_langgraph.graph —— StateGraph（声明） + CompiledStateGraph（Pregel 风格超步运行时）。

真实侧对应 ``langgraph/graph/state.py``（StateGraph / CompiledStateGraph）与
``langgraph/pregel/``（main.py 的 Pregel 循环、_algo.py 的 BSP 调度、_runner.py 的并发任务）。

核心语义（与真实对齐）：
1. 状态 schema 用 TypedDict 声明；字段注解为 ``Annotated[T, reducer]`` 时该字段是 reducer 通道，
   否则是 LastValue（同一超步只允许写一次，否则 InvalidUpdateError）。
2. 调度是「超步 / BSP」：同一超步内的节点并发执行，都读同一份状态快照；超步结束后统一
   把各节点返回的 dict 折叠进通道，再计算下一超步任务。
3. 边：``add_edge(a, b)`` 普通边；``add_edge([a, b], c)`` 汇合边（a、b 都完成才触发 c）；
   ``add_conditional_edges(a, path, path_map)`` 条件边，path 可返回节点名 / 节点名列表 / Send / Send 列表。
4. 节点可返回：dict（状态更新）、None、``Command(update=, goto=)``。
5. ``Send(node, arg)``：把 arg 直接作为节点输入投递（不经过状态 schema），可一次派发多个（map-reduce）。
6. ``interrupt(value)``：节点挂起；带 checkpointer 时当前超步的检查点会记录 pending_tasks，
   ``invoke(Command(resume=v), config)`` 会从挂起的任务重跑，interrupt() 这次返回 v。
7. checkpointer：每个超步结束落一次检查点；``get_state`` / ``get_state_history`` / ``update_state``。
"""
from __future__ import annotations

import asyncio
import copy
import inspect
import itertools
import logging
import typing
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence, get_args, get_origin, get_type_hints

from .channels import MISSING, AnyValue, BaseChannel, BinaryOperatorAggregate, EphemeralValue, LastValue, Topic
from .checkpointer import InMemorySaver
from .config import Runtime, get_stream_writer, reset_runtime_context, set_runtime_context
from .errors import (
    EmptyChannelError, EmptyInputError, GraphInterrupt, GraphRecursionError, GraphValueError,
    InvalidUpdateError, LangGraphError,
)
from .types import (
    END, START, Command, Interrupt, PregelTask, RetryPolicy, Send, StateSnapshot,
    TaskInterruptContext, _NO_RESUME, reset_interrupt_context, set_interrupt_context,
)

logger = logging.getLogger("mini_langgraph.graph")

DEFAULT_RECURSION_LIMIT = 25
_TRANSIENT_KEYS = {"__interrupt__"}


def _normalize_config(config: dict | None) -> dict:
    cfg = copy.deepcopy(config) if config else {}
    cfg.setdefault("configurable", {})
    return cfg


def _schema_keys(schema: Any) -> list[str]:
    if schema is None:
        return []
    try:
        hints = get_type_hints(schema, include_extras=True)
    except Exception:
        hints = getattr(schema, "__annotations__", {})
    return list(hints.keys())


def channels_from_schema(schema: Any) -> dict[str, Callable[[], BaseChannel]]:
    """TypedDict → {字段名: 通道工厂}；``Annotated[T, reducer]`` 走 BinaryOperatorAggregate。"""
    try:
        hints = get_type_hints(schema, include_extras=True)
    except Exception:
        hints = dict(getattr(schema, "__annotations__", {}))
    if not hints:
        raise ValueError(f"State schema {schema!r} has no annotated fields.")
    specs: dict[str, Callable[[], BaseChannel]] = {}
    for name, hint in hints.items():
        origin = get_origin(hint)
        if origin is typing.Annotated:
            args = get_args(hint)
            base, extras = args[0], list(args[1:])
            reducer = next((e for e in extras if callable(e)), None)
            if reducer is not None:
                specs[name] = (lambda r=reducer, t=base: BinaryOperatorAggregate(t, r))
                continue
            specs[name] = (lambda t=base: LastValue(t))
        else:
            specs[name] = (lambda t=hint: LastValue(t))
    return specs


@dataclass
class NodeSpec:
    name: str
    func: Any
    input_schema: Any = None
    retry_policy: Any = None
    metadata: dict = field(default_factory=dict)


@dataclass
class Branch:
    source: str
    path: Any
    path_map: dict[str, str] | None = None


@dataclass
class _Task:
    id: str
    name: str
    input: Any = None          # None = 读状态；非 None = Send 负载
    path: tuple = ()
    interrupts: list = field(default_factory=list)   # [{value, id}]
    resume_values: list = field(default_factory=list)
    label: str = "pregel_pull"
    static_halted: bool = False   # 是否已在 interrupt_before 静态断点处停过一次（下次续跑要放行）

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "input": self.input, "path": list(self.path),
                "interrupts": copy.deepcopy(self.interrupts), "label": self.label,
                "static_halted": self.static_halted}


def _task_from_dict(d: dict) -> _Task:
    return _Task(id=d["id"], name=d["name"], input=d.get("input"), path=tuple(d.get("path", ())),
                 interrupts=list(d.get("interrupts", [])), label=d.get("label", "pregel_pull"),
                 static_halted=bool(d.get("static_halted", False)))


@dataclass
class _TaskResult:
    kind: str                  # "ok" | "interrupt"
    update: dict = field(default_factory=dict)
    goto: Any = None           # Command.goto 或 None
    has_goto: bool = False
    interrupts: list = field(default_factory=list)
    custom: list = field(default_factory=list)


class GraphView:
    """``CompiledStateGraph.get_graph()`` 的返回值：给 draw_ascii / draw_mermaid 用。"""

    def __init__(self, nodes: list[str], edges: list[tuple[str, str]], branches: list[Branch]):
        self.nodes = list(nodes)
        self.edges = list(edges)
        self.branches = list(branches)

    def draw_ascii(self) -> str:
        lines = ["+-----------+"]
        lines.append("|  Graph    |")
        lines.append("+-----------+")
        for n in self.nodes:
            label = "START" if n == START else ("END" if n == END else n)
            lines.append(f"  {label}")
        for a, b in self.edges:
            lines.append(f"  {a} -> {b}")
        for br in self.branches:
            targets = sorted(set(br.path_map.values())) if br.path_map else ["<dynamic>"]
            for t in targets:
                lines.append(f"  {br.source} --({getattr(br.path, '__name__', 'path')})--> {t}")
        return "\n".join(lines)

    def draw_mermaid(self) -> str:
        lines = ["graph TD;"]
        for a, b in self.edges:
            lines.append(f"    {a} --> {b};")
        for br in self.branches:
            targets = sorted(set(br.path_map.values())) if br.path_map else ["<dynamic>"]
            for t in targets:
                lines.append(f"    {br.source} -.-> {t};")
        return "\n".join(lines)


class StateGraph:
    """声明式图定义；``compile()`` 得到可运行的 ``CompiledStateGraph``。"""

    def __init__(self, state_schema: Any, context_schema: Any = None, *, input_schema: Any = None,
                 output_schema: Any = None):
        self.state_schema = state_schema
        self.context_schema = context_schema
        self.input_schema = input_schema
        self.output_schema = output_schema
        self.channel_specs = channels_from_schema(state_schema)
        self.nodes: dict[str, NodeSpec] = {}
        self.edges: list[tuple[tuple[str, ...], str]] = []
        self.branches: dict[str, list[Branch]] = {}

    # -- 节点 ----------------------------------------------------------------
    def add_node(self, node: Any, action: Any = None, *, retry_policy: Any = None,
                 metadata: dict | None = None, input_schema: Any = None) -> "StateGraph":
        if action is None:
            if not callable(node) and not isinstance(node, CompiledStateGraph):
                raise ValueError("add_node(node, action) requires a callable action.")
            name, action = getattr(node, "__name__", None), node
            if not name:
                raise ValueError("Node function must have a __name__ or be passed as add_node(name, fn).")
        else:
            name = node
        if not isinstance(name, str) or not name:
            raise ValueError(f"Node name must be a non-empty string, got {name!r}.")
        if name in (START, END):
            raise ValueError(f"Node name {name!r} is reserved.")
        if ":" in name:
            raise ValueError(f"Node name {name!r} cannot contain ':' (reserved for namespaces).")
        if name in self.nodes:
            raise ValueError(f"Node {name!r} already exists in the graph.")
        if not (callable(action) or isinstance(action, CompiledStateGraph)):
            raise ValueError(f"Action for node {name!r} must be a callable or compiled graph.")
        self.nodes[name] = NodeSpec(name=name, func=action, input_schema=input_schema,
                                    retry_policy=retry_policy, metadata=dict(metadata or {}))
        return self

    def add_sequence(self, nodes: Sequence[Any]) -> "StateGraph":
        names: list[str] = []
        for item in nodes:
            if isinstance(item, tuple):
                name, fn = item
                self.add_node(name, fn)
            else:
                name = getattr(item, "__name__", None) or f"node_{len(self.nodes)}"
                self.add_node(name, item)
            names.append(name)
        for a, b in zip(names, names[1:]):
            self.add_edge(a, b)
        return self

    # -- 边 ------------------------------------------------------------------
    def _check_key(self, key: str, *, allow_start: bool = True, allow_end: bool = True) -> None:
        if key == START and allow_start:
            return
        if key == END and allow_end:
            return
        if key not in self.nodes:
            if key in (START, END):
                raise ValueError(f"Edge key {key!r} is not allowed in this position.")
            raise ValueError(f"Node {key!r} not found in the graph.")

    def add_edge(self, start_key: Any, end_key: str) -> "StateGraph":
        starts = tuple(start_key) if isinstance(start_key, (list, tuple)) else (start_key,)
        if not starts:
            raise ValueError("add_edge requires at least one start key.")
        for s in starts:
            if s == START and len(starts) > 1:
                raise ValueError("Cannot use START in a join edge.")
            self._check_key(s)
        self._check_key(end_key, allow_start=False)
        if end_key == START:
            raise ValueError("Cannot add an edge to START.")
        if END in starts:
            raise ValueError("Cannot add an edge from END.")
        self.edges.append((starts, end_key))
        return self

    def add_conditional_edges(self, source: str, path: Any, path_map: Any = None) -> "StateGraph":
        self._check_key(source)
        if not callable(path) and not isinstance(path, CompiledStateGraph):
            raise ValueError("path must be a callable or a compiled graph.")
        if path_map is not None:
            if isinstance(path_map, (list, tuple)):
                path_map = {k: k for k in path_map}
            if not isinstance(path_map, dict):
                raise ValueError("path_map must be a dict or a list.")
            for v in path_map.values():
                self._check_key(v, allow_start=False)
        self.branches.setdefault(source, []).append(Branch(source=source, path=path, path_map=path_map))
        return self

    def set_entry_point(self, key: str) -> "StateGraph":
        return self.add_edge(START, key)

    def set_finish_point(self, key: str) -> "StateGraph":
        return self.add_edge(key, END)

    def set_conditional_entry_point(self, path: Any, path_map: Any = None) -> "StateGraph":
        return self.add_conditional_edges(START, path, path_map)

    # -- 编译 ----------------------------------------------------------------
    def compile(
        self,
        checkpointer: Any = None,
        *,
        store: Any = None,
        interrupt_before: Any = None,
        interrupt_after: Any = None,
        debug: bool = False,
        name: str | None = None,
        cache: Any = None,
        transformers: Any = None,
    ) -> "CompiledStateGraph":
        if not self.nodes:
            raise ValueError("Graph must have at least one node before compile().")
        for starts, end in self.edges:
            for s in starts:
                self._check_key(s)
            self._check_key(end, allow_start=False)
        # 校验：普通边 + 条件边的目标必须存在
        return CompiledStateGraph(
            state_schema=self.state_schema,
            context_schema=self.context_schema,
            input_schema=self.input_schema,
            output_schema=self.output_schema,
            channel_specs=dict(self.channel_specs),
            nodes=dict(self.nodes),
            edges=list(self.edges),
            branches={k: list(v) for k, v in self.branches.items()},
            checkpointer=checkpointer,
            store=store,
            interrupt_before=set(_as_name_set(interrupt_before)),
            interrupt_after=set(_as_name_set(interrupt_after)),
            debug=debug,
            name=name or "LangGraph",
        )


def _as_name_set(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


class CompiledStateGraph:
    def __init__(self, *, state_schema, context_schema, input_schema, output_schema, channel_specs,
                 nodes, edges, branches, checkpointer=None, store=None, interrupt_before=None,
                 interrupt_after=None, debug=False, name="LangGraph"):
        self.state_schema = state_schema
        self.context_schema = context_schema
        self.input_schema = input_schema or state_schema
        self.output_schema = output_schema or state_schema
        self.channel_specs = channel_specs
        self.nodes: dict[str, NodeSpec] = nodes
        self.edges = edges
        self.branches: dict[str, list[Branch]] = branches
        self.checkpointer = checkpointer
        self.store = store
        self.interrupt_before = set(interrupt_before or ())
        self.interrupt_after = set(interrupt_after or ())
        self.debug = debug
        self.name = name
        self.recursion_limit = DEFAULT_RECURSION_LIMIT
        self._task_counter = itertools.count(1)
        self._validate_edges()

    # ------------------------------------------------------------------ 校验
    def _validate_edges(self) -> None:
        for starts, end in self.edges:
            for s in starts:
                if s != START and s not in self.nodes:
                    raise ValueError(f"Edge start {s!r} not in graph.")
            if end != END and end not in self.nodes:
                raise ValueError(f"Edge target {end!r} not in graph.")
        for src, brs in self.branches.items():
            if src != START and src not in self.nodes:
                raise ValueError(f"Branch source {src!r} not in graph.")
            for br in brs:
                if br.path_map:
                    for k, v in br.path_map.items():
                        if v != END and v not in self.nodes:
                            raise ValueError(f"path_map target {v!r} (key {k!r}) not in graph.")

    # ------------------------------------------------------------------ 图视图
    def get_graph(self) -> GraphView:
        nodes = [START] + list(self.nodes) + [END]
        edges: list[tuple[str, str]] = []
        for starts, end in self.edges:
            if len(starts) == 1:
                edges.append((starts[0], end))
            else:
                edges.append((f"join({','.join(starts)})", end))
        brs = [b for lst in self.branches.values() for b in lst]
        return GraphView(nodes, edges, brs)

    # ------------------------------------------------------------------ 工具
    def _new_channels(self) -> dict[str, BaseChannel]:
        chans: dict[str, BaseChannel] = {}
        for name, factory in self.channel_specs.items():
            ch = factory()
            ch.key = name
            chans[name] = ch
        return chans

    def _snapshot(self, channels: Mapping[str, BaseChannel]) -> dict:
        out: dict[str, Any] = {}
        for name, ch in channels.items():
            if ch.is_set():
                out[name] = ch.get()
        return out

    def _channel_values(self, channels: Mapping[str, BaseChannel]) -> dict:
        return {n: ch.checkpoint() for n, ch in channels.items() if ch.is_set()}

    def _versions(self, channels: Mapping[str, BaseChannel]) -> dict:
        return {n: ch.version for n, ch in channels.items() if ch.is_set()}

    def _restore(self, channels: dict[str, BaseChannel], cp: dict) -> None:
        values = cp.get("channel_values", {})
        for name, ch in channels.items():
            ch.from_checkpoint(values.get(name, MISSING))

    def _new_task(self, name: str, payload: Any = None, label: str = "pregel_pull") -> _Task:
        n = next(self._task_counter)
        tid = f"task-{n:03d}" if payload is None else f"send-{n:03d}"
        path = ("__pregel_push", name) if payload is not None else ("__pregel_pull", name)
        return _Task(id=tid, name=name, input=payload, path=path, label=label)

    # ------------------------------------------------------------------ 调用节点
    def _call_node(self, node: NodeSpec, node_input: Any, config: dict, context: Any, task_id: str) -> Any:
        fn = node.func
        if isinstance(fn, CompiledStateGraph):
            return fn.invoke(node_input, None, context=context)
        runtime = Runtime(context=context, store=self.store, stream_writer=get_stream_writer(),
                          config=config, task_id=task_id)
        try:
            sig = inspect.signature(fn)
        except (TypeError, ValueError):
            sig = None
        if sig is not None:
            params = list(sig.parameters)
            if len(params) >= 2:
                second = params[1]
                if second == "runtime":
                    return fn(node_input, runtime)
                if second == "config":
                    return fn(node_input, config)
        return fn(node_input)

    def _run_task(self, task: _Task, snapshot: dict, config: dict, context: Any, channels) -> _TaskResult:
        node = self.nodes[task.name]
        if task.input is not None:
            node_input = task.input
        elif node.input_schema is not None:
            keys = set(_schema_keys(node.input_schema))
            node_input = {k: v for k, v in snapshot.items() if k in keys}
        else:
            node_input = dict(snapshot)

        custom: list = []

        def writer(value: Any) -> None:
            custom.append(value)

        tokens = set_runtime_context(writer, config, self.store)
        ctx = TaskInterruptContext(resume_values=task.resume_values,
                                   interrupt_ids=[it["id"] for it in task.interrupts])
        tok_i = set_interrupt_context(ctx)
        try:
            policy = node.retry_policy
            attempts = policy.max_attempts if isinstance(policy, RetryPolicy) else 1
            for attempt in range(attempts):
                try:
                    out = self._call_node(node, node_input, config, context, task.id)
                    break
                except GraphInterrupt:
                    raise
                except BaseException as exc:  # noqa: BLE001
                    retry_on = policy.retry_on if isinstance(policy, RetryPolicy) else Exception
                    if attempt + 1 < attempts and isinstance(exc, retry_on):
                        continue
                    raise
        except GraphInterrupt as gi:
            pending = ctx.pending or [gi.interrupt]
            return _TaskResult(kind="interrupt", custom=custom,
                               interrupts=[{"value": it.value, "id": it.id} for it in pending])
        finally:
            reset_interrupt_context(tok_i)
            reset_runtime_context(tokens)

        if out is None:
            return _TaskResult(kind="ok", update={}, custom=custom)
        if isinstance(out, Command):
            upd = out.update or {}
            if not isinstance(upd, Mapping):
                raise InvalidUpdateError(f"Expected dict, got {upd!r}")
            return _TaskResult(kind="ok", update=dict(upd), goto=out.goto,
                               has_goto=bool(_goto_items(out.goto)), custom=custom)
        if isinstance(out, Mapping):
            return _TaskResult(kind="ok", update=dict(out), custom=custom)
        raise InvalidUpdateError(f"Expected dict, got {out!r}")

    # ------------------------------------------------------------------ 边求值
    def _eval_path(self, path: Any, state: dict, config: dict) -> Any:
        if isinstance(path, CompiledStateGraph):
            return path.invoke(state)
        try:
            sig = inspect.signature(path)
            nparams = len([p for p in sig.parameters.values()
                           if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                           and p.default is inspect.Parameter.empty])
        except (TypeError, ValueError):
            nparams = 1
        if nparams >= 2:
            return path(state, config)
        return path(state)

    def _resolve_branch_output(self, key: Any, br: Branch) -> list:
        """把条件边返回值解析成 [str | Send] 列表。"""
        out = key if isinstance(key, (list, tuple)) else [key]
        resolved: list = []
        for item in out:
            if isinstance(item, Send):
                resolved.append(item)
            elif isinstance(item, str):
                if br.path_map is not None:
                    if item not in br.path_map:
                        raise InvalidUpdateError(
                            f"Branch from {br.source!r} returned {item!r}, which is not in path_map {sorted(br.path_map)}."
                        )
                    resolved.append(br.path_map[item])
                else:
                    resolved.append(item)
            elif item == END:
                resolved.append(END)
            else:
                raise InvalidUpdateError(f"Invalid branch return value: {item!r}")
        return resolved

    def _targets_from(self, target: Any, task_label: str = "pregel_pull") -> list[_Task]:
        """把 Command.goto 的取值转成任务列表。"""
        items = _goto_items(target)
        tasks: list[_Task] = []
        for item in items:
            if isinstance(item, Send):
                tasks.append(self._new_task(item.node, item.arg, label="pregel_push"))
            elif isinstance(item, str):
                if item == END:
                    continue
                if item not in self.nodes and item != START:
                    raise InvalidUpdateError(f"Command.goto target {item!r} not found in graph.")
                if item != START:
                    tasks.append(self._new_task(item, None, label=task_label))
            else:
                raise InvalidUpdateError(f"Invalid goto target: {item!r}")
        return tasks

    def _advance(self, completed: list[_Task], snapshot_after: dict, config: dict) -> list[_Task]:
        """根据本超步完成的节点，计算下一超步任务（普通边、汇合边、条件边、Command.goto）。"""
        completed_names = {t.name for t in completed}
        next_tasks: list[_Task] = []
        emitted_normal: set[str] = set()

        def add_normal(name: str) -> None:
            if name == END or name in emitted_normal:
                return
            emitted_normal.add(name)
            next_tasks.append(self._new_task(name))

        for task in completed:
            node = task.name
            if task in getattr(self, "_goto_tasks", []):
                pass
            if getattr(task, "_has_goto", False):
                for nt in self._targets_from(task._goto):
                    if nt.input is None:
                        if nt.name in emitted_normal:
                            continue
                        emitted_normal.add(nt.name)
                    next_tasks.append(nt)
                continue
            # 普通边 + 汇合边
            for starts, end in self.edges:
                if len(starts) == 1 and starts[0] == node:
                    if end != END:
                        add_normal(end)
                elif len(starts) > 1 and node in starts and all(s in completed_names for s in starts):
                    if end != END:
                        add_normal(end)
            # 条件边
            for br in self.branches.get(node, []):
                raw = self._eval_path(br.path, snapshot_after, config)
                for tgt in self._resolve_branch_output(raw, br):
                    if isinstance(tgt, Send):
                        if tgt.node not in self.nodes:
                            raise InvalidUpdateError(f"Send target {tgt.node!r} not found in graph.")
                        next_tasks.append(self._new_task(tgt.node, tgt.arg, label="pregel_push"))
                    elif tgt != END:
                        add_normal(tgt)
        return next_tasks

    def _initial_tasks(self, snapshot: dict, config: dict) -> list[_Task]:
        tasks: list[_Task] = []
        seen: set[str] = set()
        for starts, end in self.edges:
            if len(starts) == 1 and starts[0] == START and end != END and end not in seen:
                seen.add(end)
                tasks.append(self._new_task(end))
        for br in self.branches.get(START, []):
            raw = self._eval_path(br.path, snapshot, config)
            for tgt in self._resolve_branch_output(raw, br):
                if isinstance(tgt, Send):
                    tasks.append(self._new_task(tgt.node, tgt.arg, label="pregel_push"))
                elif tgt != END and tgt not in seen:
                    seen.add(tgt)
                    tasks.append(self._new_task(tgt))
        return tasks

    # ------------------------------------------------------------------ 检查点
    def _save_checkpoint(self, channels, tid, ns, parent_id, step, source, pending: list[_Task],
                         update: dict | None = None) -> str | None:
        saver = self.checkpointer
        if saver is None:
            return None
        cp = {
            "channel_values": self._channel_values(channels),
            "pending_tasks": [t.to_dict() for t in pending],
            "step": step,
        }
        md = {"source": source, "step": step, "parents": {}}
        if update:
            md["writes"] = update
        cfg = {"configurable": {"thread_id": str(tid), "checkpoint_ns": ns, "checkpoint_id": parent_id}}
        new_cfg = saver.put(cfg, cp, md, self._versions(channels))
        return new_cfg["configurable"]["checkpoint_id"]

    # ------------------------------------------------------------------ 执行主循环
    def _execute(self, input: Any, config: dict, context: Any, recursion_limit: int | None):
        config = _normalize_config(config)
        conf = config["configurable"]
        saver = self.checkpointer
        tid = conf.get("thread_id")
        ns = str(conf.get("checkpoint_ns", ""))
        if saver is not None and tid is None:
            raise ValueError(
                "Checkpointer requires a 'thread_id' in config['configurable'], e.g. "
                "{'configurable': {'thread_id': 't1'}}."
            )
        limit = recursion_limit or config.get("recursion_limit") or self.recursion_limit
        channels = self._new_channels()

        parent_id: str | None = None
        resume_values: dict[str, list] = {}
        step = -1
        pending_tasks: list[_Task] = []
        pending_interrupts: list[Interrupt] = []
        new_interrupts: list[Interrupt] = []

        if isinstance(input, Command):
            if input.resume is _NO_RESUME:
                raise GraphValueError(
                    "Command passed as graph input must set resume=<value>; "
                    "use Command(update=..., goto=...) only as a node return value."
                )
            if saver is None:
                raise GraphValueError("Cannot resume with Command(resume=...) without a checkpointer.")
            tup = saver.get_tuple(config)
            if tup is None:
                raise GraphValueError(f"Thread {tid!r} has no checkpoint to resume from.")
            self._restore(channels, tup.checkpoint)
            parent_id = tup.checkpoint["id"]
            step = tup.checkpoint.get("step", -1) + 1
            pending_tasks = [_task_from_dict(d) for d in tup.checkpoint.get("pending_tasks", [])]
            if not pending_tasks:
                # 没有挂起任务：把 resume 当普通继续（无事可做，直接返回当前状态）
                result = self._output(self._snapshot(channels))
                yield ("__result__", result)
                return
            all_its = [it for t in pending_tasks for it in t.interrupts]
            rv = input.resume
            if isinstance(rv, dict) and all_its and set(map(str, rv.keys())) == {it["id"] for it in all_its}:
                resume_values = {t.id: [rv[it["id"]] for it in t.interrupts] for t in pending_tasks}
            else:
                resume_values = {t.id: [rv] for t in pending_tasks}
            for t in pending_tasks:
                t.resume_values = resume_values.get(t.id, [])
        elif input is None:
            if saver is None:
                raise EmptyInputError(f"Received no input for {self._input_keys()}")
            tup = saver.get_tuple(config)
            if tup is None:
                raise EmptyInputError(f"Received no input for {self._input_keys()}")
            self._restore(channels, tup.checkpoint)
            parent_id = tup.checkpoint["id"]
            step = tup.checkpoint.get("step", -1) + 1
            pending_tasks = [_task_from_dict(d) for d in tup.checkpoint.get("pending_tasks", [])]
            if not pending_tasks:
                result = self._output(self._snapshot(channels))
                yield ("values", result)
                yield ("__result__", result)
                return
        else:
            if not isinstance(input, Mapping):
                raise InvalidUpdateError(f"Expected dict, got {input!r}")
            # 已有线程：先恢复上一检查点，再把本次 input 折叠进去（多轮对话依赖此语义）
            existing = saver.get_tuple(config) if saver is not None else None
            if existing is not None:
                self._restore(channels, existing.checkpoint)
                parent_id = existing.checkpoint["id"]
            for k, v in input.items():
                if k in channels:
                    channels[k].update([v])
            snapshot = self._snapshot(channels)
            pending_tasks = self._initial_tasks(snapshot, config)
            if saver is not None:
                parent_id = self._save_checkpoint(channels, tid, ns, parent_id, -1, "input", pending_tasks)

        # 首次 values 事件（输入态）
        yield ("values", self._output(self._snapshot(channels), output=False))

        if step < 0:
            step = 0

        while pending_tasks:
            if step >= limit:
                raise GraphRecursionError(
                    f"Recursion limit of {limit} reached without hitting a stop condition. "
                    "You can increase the limit by setting the `recursion_limit` config key."
                )
            snapshot = self._snapshot(channels)

            # interrupt_before：这些任务不执行，直接以 pending 状态停下。
            # 已经在该断点停过一次的任务（static_halted=True）在续跑时要放行，否则永远卡在断点。
            halt = [t for t in pending_tasks if t.name in self.interrupt_before and not t.static_halted]
            if halt:
                for t in pending_tasks:
                    if t.name in self.interrupt_before:
                        t.static_halted = True
                if saver is not None:
                    parent_id = self._save_checkpoint(channels, tid, ns, parent_id, step - 1, "loop", pending_tasks)
                break
            run_tasks = [t for t in pending_tasks if t not in halt]
            for t in run_tasks:
                t.static_halted = False

            # 并发执行本超步任务（结果按任务顺序归并，保证确定性）
            if len(run_tasks) > 1:
                with ThreadPoolExecutor(max_workers=min(len(run_tasks), 8)) as pool:
                    results = list(pool.map(lambda t: self._run_task(t, snapshot, config, context, channels), run_tasks))
            else:
                results = [self._run_task(run_tasks[0], snapshot, config, context, channels)]

            # 发出 task 级事件 + custom
            for task, res in zip(run_tasks, results):
                yield ("tasks", {"id": task.id, "name": task.name, "input": task.input, "triggers": (f"branch:to:{task.name}",)})
                if self.debug:
                    yield ("debug", {"step": step, "type": "task", "step_id": step,
                                     "payload": {"id": task.id, "name": task.name, "input": task.input}})
                for c in res.custom:
                    yield ("custom", c)

            # 归并写入
            completed: list[_Task] = []
            interrupted: list[_Task] = []
            new_interrupts: list[Interrupt] = []
            per_key_writes: dict[str, list] = {}
            pending_results: list[tuple[_Task, _TaskResult]] = []
            for task, res in zip(run_tasks, results):
                if res.kind == "interrupt":
                    nt = _Task(id=task.id, name=task.name, input=task.input, path=task.path,
                               interrupts=res.interrupts)
                    interrupted.append(nt)
                    for it in res.interrupts:
                        new_interrupts.append(Interrupt(value=it["value"], id=it["id"]))
                else:
                    task._has_goto = res.has_goto
                    task._goto = res.goto
                    completed.append(task)
                    for k, v in res.update.items():
                        if k in channels:
                            per_key_writes.setdefault(k, []).append(v)
                    pending_results.append((task, res))

            for k, vals in per_key_writes.items():
                channels[k].update(vals)

            snapshot_after = self._snapshot(channels)

            # updates 事件（按任务顺序逐个发，Send 的每个 task 单独一条，与真实 updates 流一致）
            for task, res in pending_results:
                upd = {k: v for k, v in res.update.items() if k in channels}
                yield ("updates", {task.name: upd})
                if self.debug:
                    yield ("debug", {"step": step, "type": "task_result", "step_id": step,
                                     "payload": {"id": task.id, "name": task.name, "result": upd}})
                yield ("tasks", {"id": task.id, "name": task.name, "error": None, "result": upd, "interrupts": []})

            # 下一超步任务
            if interrupted:
                next_tasks = interrupted
                for t in next_tasks:
                    for it in t.interrupts:
                        pass
            else:
                next_tasks = self._advance(completed, snapshot_after, config)

            # interrupt_after：本步完成后停下，不让 next_tasks 执行（checkpoint 里保留它们）
            if any(t.name in self.interrupt_after for t in completed):
                if saver is not None:
                    parent_id = self._save_checkpoint(channels, tid, ns, parent_id, step, "loop", next_tasks)
                yield ("values", self._output(snapshot_after))
                pending_tasks = next_tasks
                break

            if saver is not None:
                parent_id = self._save_checkpoint(channels, tid, ns, parent_id, step, "loop", next_tasks)

            for ch in channels.values():
                ch.clear_ephemeral()

            step += 1
            pending_tasks = next_tasks
            for ch in channels.values():
                if isinstance(ch, EphemeralValue):
                    ch.value = MISSING

            if not pending_tasks:
                yield ("values", self._output(snapshot_after))
                break
            if interrupted:
                # 有中断：本超步的状态照常发出；最终结果里附带 __interrupt__
                yield ("values", self._output(snapshot_after))
                break
            yield ("values", self._output(snapshot_after))
            continue

        final = self._output(self._snapshot(channels))
        if new_interrupts:
            pending_interrupts = new_interrupts
        if pending_interrupts:
            final = dict(final)
            final["__interrupt__"] = pending_interrupts
            yield ("values", final)
        yield ("__result__", final)

    def _input_keys(self) -> list[str]:
        return list(self.channel_specs.keys())

    def _output(self, state: dict, output: bool = True) -> dict:
        if not output or self.output_schema is self.state_schema:
            return dict(state)
        keys = set(_schema_keys(self.output_schema))
        return {k: v for k, v in state.items() if k in keys}

    # ------------------------------------------------------------------ 对外 API
    def _modes(self, stream_mode: Any) -> tuple[list[str], bool]:
        if isinstance(stream_mode, str):
            modes = [stream_mode]
            single = True
        else:
            modes = list(stream_mode)
            single = False
        allowed = {"values", "updates", "custom", "debug", "tasks", "checkpoints"}
        for m in modes:
            if m == "messages":
                raise ValueError(
                    "stream_mode='messages' is not supported by mini_langgraph (needs a streaming chat model); "
                    "use stream_mode='custom' with get_stream_writer() instead."
                )
            if m not in allowed:
                raise ValueError(f"Unsupported stream_mode {m!r}; supported: {sorted(allowed | {'messages (real only)'})}")
        return modes, single

    def stream(self, input: Any, config: dict | None = None, *, context: Any = None,
               stream_mode: Any = "updates", recursion_limit: int | None = None, **kwargs):
        modes, single = self._modes(stream_mode)
        for ev in self._execute(input, config or {}, context, recursion_limit):
            if ev[0] == "__result__":
                continue
            mode, chunk = ev
            if mode not in modes:
                continue
            if single:
                yield chunk
            else:
                yield (mode, chunk)

    def invoke(self, input: Any, config: dict | None = None, *, context: Any = None,
               stream_mode: str = "values", recursion_limit: int | None = None, **kwargs) -> dict:
        result = None
        for ev in self._execute(input, config or {}, context, recursion_limit):
            if ev[0] == "__result__":
                result = ev[1]
        return result if result is not None else {}

    async def ainvoke(self, input: Any, config: dict | None = None, *, context: Any = None,
                      stream_mode: str = "values", recursion_limit: int | None = None, **kwargs) -> dict:
        return await asyncio.to_thread(self.invoke, input, config, context=context, recursion_limit=recursion_limit)

    async def astream(self, input: Any, config: dict | None = None, *, context: Any = None,
                      stream_mode: Any = "updates", recursion_limit: int | None = None, **kwargs):
        for chunk in self.stream(input, config, context=context, stream_mode=stream_mode, recursion_limit=recursion_limit):
            yield chunk

    # ------------------------------------------------------------------ 状态查询 / 修改
    def _tuple_or_raise(self, config: dict):
        if self.checkpointer is None:
            raise ValueError("This graph has no checkpointer; pass checkpointer=InMemorySaver() at compile().")
        tup = self.checkpointer.get_tuple(_normalize_config(config))
        return tup

    def _snapshot_from_tuple(self, tup, requested_config: dict) -> StateSnapshot:
        cp = tup.checkpoint
        pending = cp.get("pending_tasks", [])
        tasks = []
        interrupts: list[Interrupt] = []
        for p in pending:
            its = tuple(Interrupt(value=i["value"], id=i["id"]) for i in p.get("interrupts", []))
            interrupts.extend(its)
            tasks.append(PregelTask(id=p["id"], name=p["name"], path=tuple(p.get("path", ())),
                                    interrupts=its, state=None, result=None))
        return StateSnapshot(
            values=copy.deepcopy(cp.get("channel_values", {})),
            next=tuple(p["name"] for p in pending),
            config=tup.config,
            metadata=copy.deepcopy(tup.metadata),
            created_at=cp.get("ts"),
            parent_config=tup.parent_config,
            tasks=tuple(tasks),
            interrupts=tuple(interrupts),
        )

    def get_state(self, config: dict, *, subgraphs: bool = False) -> StateSnapshot:
        tup = self._tuple_or_raise(config)
        if tup is None:
            cfg = _normalize_config(config)
            return StateSnapshot(values={}, next=(), config=cfg, metadata=None, created_at=None,
                                 parent_config=None, tasks=(), interrupts=())
        return self._snapshot_from_tuple(tup, config)

    def get_state_history(self, config: dict, *, filter: Any = None, before: dict | None = None,
                          limit: int | None = None) -> Iterator[StateSnapshot]:
        if self.checkpointer is None:
            raise ValueError("This graph has no checkpointer; pass checkpointer=InMemorySaver() at compile().")
        cfg = _normalize_config(config)
        for tup in self.checkpointer.list(cfg, before=before, limit=limit):
            snap = self._snapshot_from_tuple(tup, cfg)
            if filter is not None:
                if callable(filter):
                    if not filter(snap):
                        continue
                elif isinstance(filter, dict):
                    if not all((snap.metadata or {}).get(k) == v for k, v in filter.items()):
                        continue
            yield snap

    def update_state(self, config: dict, values: dict, as_node: str | None = None, task_id: str | None = None) -> dict:
        """把 values 当一个「来自 as_node 的更新」写进新检查点；返回带 checkpoint_id 的 config。

        与真实一致：as_node 给出时按该节点的出边重算 next（下次 invoke(None) 从其后继继续）；
        不给 as_node 时保留原 pending 任务。
        """
        if self.checkpointer is None:
            raise ValueError("This graph has no checkpointer; pass checkpointer=InMemorySaver() at compile().")
        cfg = _normalize_config(config)
        tup = self.checkpointer.get_tuple(cfg)
        if tup is None:
            raise ValueError(f"No checkpoint found for thread {cfg['configurable'].get('thread_id')!r}.")
        if as_node is not None and as_node not in self.nodes:
            raise InvalidUpdateError(f"Node {as_node!r} does not exist in the graph.")
        channels = self._new_channels()
        self._restore(channels, tup.checkpoint)
        for k, v in values.items():
            if k in channels:
                channels[k].update([v])
        snapshot_after = self._snapshot(channels)
        if as_node is not None:
            fake = _Task(id="update", name=as_node)
            next_tasks = self._advance([fake], snapshot_after, cfg)
            # 更新后不再保留中断状态
        else:
            next_tasks = [_task_from_dict(d) for d in tup.checkpoint.get("pending_tasks", [])]
        step = tup.checkpoint.get("step", -1) + 1
        new_id = self._save_checkpoint(
            channels, cfg["configurable"].get("thread_id"), str(cfg["configurable"].get("checkpoint_ns", "")),
            tup.checkpoint["id"], step - 1 if False else step, "update", next_tasks,
        )
        return {"configurable": {"thread_id": str(cfg["configurable"].get("thread_id")),
                                 "checkpoint_ns": str(cfg["configurable"].get("checkpoint_ns", "")),
                                 "checkpoint_id": new_id}}

    # 兼容：以节点名直接返回节点函数（真实侧 CompiledStateGraph.nodes 是 dict[str, PregelNode]）
    @property
    def node_names(self) -> list[str]:
        return list(self.nodes.keys())


def _goto_items(goto: Any) -> list:
    if goto is None or goto == ():
        return []
    if isinstance(goto, (str, Send)):
        return [goto]
    if isinstance(goto, (list, tuple)):
        return list(goto)
    raise InvalidUpdateError(f"Invalid goto value: {goto!r}")


__all__ = [
    "START", "END", "StateGraph", "CompiledStateGraph", "GraphView", "channels_from_schema",
    "DEFAULT_RECURSION_LIMIT",
]