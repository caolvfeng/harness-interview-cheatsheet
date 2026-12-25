"""极简 StateGraph + Checkpointer。

只复刻 DeerFlow 依赖的 LangGraph 核心语义：
- 状态 schema 与 reducer（默认覆盖，add_messages 追加/按 id 覆盖）
- 条件边与循环（agent <-> tools）
- 每一 super-step 后落 checkpoint（thread_id + checkpoint_id + next）
- interrupt / resume：节点返回 __interrupt__ 时停在当前节点，恢复时重跑该节点
- 历史查询、update_state 与跨线程 fork

真实实现是 langgraph.graph.StateGraph + BaseCheckpointSaver；本文件不引入任何第三方依赖。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from .messages import BaseMessage

END = "__end__"
START = "__start__"


def append_list(left: list[Any], right: list[Any] | None) -> list[Any]:
    return [*left, *(right or [])]


def merge_dict(left: dict[str, Any], right: dict[str, Any] | None) -> dict[str, Any]:
    merged = dict(left)
    merged.update(right or {})
    return merged


def replace(left: Any, right: Any) -> Any:
    return right


def to_jsonable(value: Any) -> Any:
    """把状态转成可 JSON 序列化的结构（消息带 __message__ 标记）。"""
    if isinstance(value, BaseMessage):
        return {"__message__": value.to_dict()}
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def from_jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value.keys()) == {"__message__"}:
            return BaseMessage.from_dict(value["__message__"])
        return {k: from_jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_jsonable(v) for v in value]
    return value


@dataclass
class Checkpoint:
    thread_id: str
    checkpoint_id: str
    step: int
    next: str | None
    state: dict[str, Any] = field(default_factory=dict)
    parent_id: str | None = None
    status: str = "running"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, jsonable: bool = True) -> dict[str, Any]:
        data = {
            "thread_id": self.thread_id,
            "checkpoint_id": self.checkpoint_id,
            "step": self.step,
            "next": self.next,
            "state": to_jsonable(self.state) if jsonable else self.state,
            "parent_id": self.parent_id,
            "status": self.status,
            "metadata": self.metadata,
        }
        return data


class InMemoryCheckpointer:
    """线程级 checkpointer；checkpoint_id 单调且确定（cp-000001）。"""

    def __init__(self) -> None:
        self._checkpoints: dict[str, list[Checkpoint]] = {}
        self._global_seq = 0

    def _next_id(self) -> str:
        self._global_seq += 1
        return f"cp-{self._global_seq:06d}"

    def put(
        self,
        thread_id: str,
        state: dict[str, Any],
        *,
        next: str | None,
        step: int,
        parent_id: str | None = None,
        status: str = "running",
        metadata: dict[str, Any] | None = None,
    ) -> Checkpoint:
        cp = Checkpoint(
            thread_id=thread_id,
            checkpoint_id=self._next_id(),
            step=step,
            next=next,
            state=copy.deepcopy(state),
            parent_id=parent_id,
            status=status,
            metadata=dict(metadata or {}),
        )
        self._checkpoints.setdefault(thread_id, []).append(cp)
        return cp

    def get(self, thread_id: str, checkpoint_id: str | None = None) -> Checkpoint | None:
        items = self._checkpoints.get(thread_id, [])
        if not items:
            return None
        if checkpoint_id is None:
            return copy.deepcopy(items[-1])
        for cp in items:
            if cp.checkpoint_id == checkpoint_id:
                return copy.deepcopy(cp)
        return None

    def history(self, thread_id: str) -> list[Checkpoint]:
        return copy.deepcopy(self._checkpoints.get(thread_id, []))

    def fork(self, thread_id: str, checkpoint_id: str, new_thread_id: str) -> Checkpoint:
        source = self.get(thread_id, checkpoint_id)
        if source is None:
            raise KeyError(f"checkpoint 不存在：{thread_id}/{checkpoint_id}")
        return self.put(
            new_thread_id,
            source.state,
            next=source.next,
            step=source.step,
            parent_id=source.checkpoint_id,
            status=source.status,
            metadata={**source.metadata, "forked_from": f"{thread_id}/{checkpoint_id}"},
        )


class StateGraph:
    def __init__(self, state_schema: dict[str, Any] | None = None) -> None:
        self.state_schema: dict[str, Any] = dict(state_schema or {})
        self.nodes: dict[str, Callable[[dict[str, Any]], dict[str, Any] | None]] = {}
        self.edges: dict[str, list[str]] = {}
        self.conditional_edges: dict[str, tuple[Callable[[dict[str, Any]], Any], dict[str, str]]] = {}
        self.entry_point: str | None = None
        self.finish_points: set[str] = {END}

    def add_node(self, name: str, fn: Callable[[dict[str, Any]], dict[str, Any] | None]) -> "StateGraph":
        if name in (START, END):
            raise ValueError(f"节点名不能是保留字：{name}")
        self.nodes[name] = fn
        return self

    def add_edge(self, start: str, end: str) -> "StateGraph":
        self.edges.setdefault(start, []).append(end)
        if start == START:
            self.entry_point = end
        return self

    def add_conditional_edges(
        self,
        start: str,
        router: Callable[[dict[str, Any]], Any],
        mapping: dict[str, str] | None = None,
    ) -> "StateGraph":
        self.conditional_edges[start] = (router, dict(mapping or {}))
        return self

    def set_entry_point(self, name: str) -> "StateGraph":
        self.entry_point = name
        return self

    def set_finish_point(self, name: str) -> "StateGraph":
        self.finish_points.add(name)
        self.edges.setdefault(name, []).append(END)
        return self

    def compile(
        self,
        checkpointer: InMemoryCheckpointer | None = None,
        recursion_limit: int = 25,
    ) -> "CompiledStateGraph":
        if self.entry_point is None:
            raise ValueError("缺少入口：请调用 add_edge(START, node) 或 set_entry_point()")
        return CompiledStateGraph(
            nodes=dict(self.nodes),
            edges={k: list(v) for k, v in self.edges.items()},
            conditional_edges=dict(self.conditional_edges),
            state_schema=dict(self.state_schema),
            entry_point=self.entry_point,
            finish_points=set(self.finish_points),
            checkpointer=checkpointer,
            recursion_limit=recursion_limit,
        )


class CompiledStateGraph:
    def __init__(
        self,
        *,
        nodes: dict[str, Callable[[dict[str, Any]], dict[str, Any] | None]],
        edges: dict[str, list[str]],
        conditional_edges: dict[str, tuple[Callable[[dict[str, Any]], Any], dict[str, str]]],
        state_schema: dict[str, Any],
        entry_point: str,
        finish_points: set[str],
        checkpointer: InMemoryCheckpointer | None,
        recursion_limit: int,
    ) -> None:
        self.nodes = nodes
        self.edges = edges
        self.conditional_edges = conditional_edges
        self.state_schema = state_schema
        self.entry_point = entry_point
        self.finish_points = finish_points
        self.checkpointer = checkpointer
        self.recursion_limit = recursion_limit

    # ---- state helpers -------------------------------------------------
    def _merge(self, current: dict[str, Any], update: dict[str, Any] | None) -> dict[str, Any]:
        merged = copy.deepcopy(current)
        for key, value in (update or {}).items():
            reducer = self.state_schema.get(key)
            if callable(reducer):
                base = merged.get(key)
                if base is None:
                    base = [] if key == "messages" else {}
                merged[key] = reducer(base, value)
            else:
                merged[key] = copy.deepcopy(value)
        return merged

    def _next_of(self, node: str, state: dict[str, Any]) -> str:
        if node in self.conditional_edges:
            router, mapping = self.conditional_edges[node]
            raw = router(state)
            if isinstance(raw, (list, tuple)):
                if not raw:
                    return END
                raw = raw[0]
            return mapping.get(str(raw), str(raw))
        targets = self.edges.get(node, [])
        if not targets:
            return END
        return targets[0]

    # ---- public API ----------------------------------------------------
    def get_state(self, config: dict[str, Any]) -> Checkpoint | None:
        if self.checkpointer is None:
            return None
        configurable = config.get("configurable", {})
        return self.checkpointer.get(
            configurable["thread_id"], configurable.get("checkpoint_id")
        )

    def get_state_history(self, config: dict[str, Any]) -> list[Checkpoint]:
        if self.checkpointer is None:
            return []
        return self.checkpointer.history(config.get("configurable", {})["thread_id"])

    def update_state(
        self,
        config: dict[str, Any],
        values: dict[str, Any],
        *,
        as_node: str | None = None,
    ) -> Checkpoint:
        if self.checkpointer is None:
            raise RuntimeError("未配置 checkpointer")
        configurable = config.get("configurable", {})
        thread_id = configurable["thread_id"]
        base = self.checkpointer.get(thread_id, configurable.get("checkpoint_id"))
        if base is None:
            raise KeyError(f"线程没有 checkpoint：{thread_id}")
        state = self._merge(base.state, values)
        next_node = as_node if as_node is not None else base.next
        return self.checkpointer.put(
            thread_id,
            state,
            next=next_node,
            step=base.step + 1,
            parent_id=base.checkpoint_id,
            status="running" if next_node != END else "done",
            metadata={"updated": True},
        )

    def invoke(
        self,
        input_state: dict[str, Any] | None,
        config: dict[str, Any] | None = None,
        *,
        event_cb: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        final_state: dict[str, Any] = {}
        for event in self._iter_run(input_state, config or {}, event_cb):
            if event["event"] == "graph_end":
                final_state = event["state"]
        return final_state

    def stream(
        self,
        input_state: dict[str, Any] | None,
        config: dict[str, Any] | None = None,
        *,
        event_cb: Callable[[dict[str, Any]], None] | None = None,
    ):
        yield from self._iter_run(input_state, config or {}, event_cb)

    def _iter_run(
        self,
        input_state: dict[str, Any] | None,
        config: dict[str, Any],
        event_cb: Callable[[dict[str, Any]], None] | None,
    ):
        configurable = config.get("configurable", {})
        thread_id = configurable.get("thread_id", "anonymous-thread")
        resume = config.get("resume")
        cp: Checkpoint | None = None

        if input_state is None:
            if self.checkpointer is None:
                raise ValueError("input_state=None 需要 checkpointer 才能恢复")
            cp = self.checkpointer.get(thread_id, configurable.get("checkpoint_id"))
            if cp is None:
                raise KeyError(f"线程没有可恢复的 checkpoint：{thread_id}")
            state = copy.deepcopy(cp.state)
            if isinstance(resume, dict):
                state = self._merge(state, resume)
            state.pop("__interrupt__", None)
            next_node = cp.next or END
            step = cp.step
            parent_id = cp.checkpoint_id
        else:
            state = copy.deepcopy(input_state)
            next_node = self.entry_point
            step = 0
            parent_id = None
            cp = None

        if self.checkpointer is not None:
            cp = self.checkpointer.put(
                thread_id,
                state,
                next=next_node if next_node != END else None,
                step=step,
                parent_id=parent_id,
                status="running",
            )
            parent_id = cp.checkpoint_id

        def emit(event: str, **payload: Any) -> dict[str, Any]:
            item = {"event": event, "thread_id": thread_id, "step": step, **payload}
            if event_cb is not None:
                event_cb(item)
            return item

        yield emit("graph_start", checkpoint_id=parent_id, next=next_node)

        while next_node != END:
            if step >= self.recursion_limit:
                state["__error__"] = f"recursion_limit_exceeded:{self.recursion_limit}"
                if self.checkpointer is not None:
                    self.checkpointer.put(
                        thread_id,
                        state,
                        next=None,
                        step=step + 1,
                        parent_id=parent_id,
                        status="error",
                        metadata={"error": "recursion_limit"},
                    )
                yield emit("graph_error", error="recursion_limit_exceeded", state=copy.deepcopy(state))
                return
            if next_node not in self.nodes:
                raise KeyError(f"未知节点：{next_node}")

            yield emit("node_start", node=next_node)
            update = self.nodes[next_node](state)
            if update is not None and not isinstance(update, dict):
                raise TypeError(f"节点 {next_node} 必须返回 dict 或 None")
            state = self._merge(state, update)

            interrupted = bool(state.get("__interrupt__"))
            if interrupted:
                following = next_node  # 恢复时重跑当前节点，拿到审批结果后继续
                status = "interrupted"
            else:
                following = self._next_of(next_node, state)
                if following in self.finish_points or following == END:
                    following = END
                status = "done" if following == END else "running"

            step += 1
            if self.checkpointer is not None:
                cp = self.checkpointer.put(
                    thread_id,
                    state,
                    next=following if following != END else None,
                    step=step,
                    parent_id=parent_id,
                    status=status,
                )
                parent_id = cp.checkpoint_id
            yield emit("node_end", node=next_node, next=following, status=status)
            if status == "interrupted":
                yield emit("graph_end", state=copy.deepcopy(state), status="interrupted")
                return
            next_node = following

        yield emit("graph_end", state=copy.deepcopy(state), status="interrupted" if state.get("__interrupt__") else "done")