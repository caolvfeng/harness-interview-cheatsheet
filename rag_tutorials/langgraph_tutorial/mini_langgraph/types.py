# -*- coding: utf-8 -*-
"""mini_langgraph.types —— Send / Command / Interrupt / interrupt() / StateSnapshot / PregelTask / RetryPolicy。

真实侧这些符号在 ``langgraph.types``（Send、Command、interrupt、Interrupt、StateSnapshot、
PregelTask、RetryPolicy、StreamMode 等）。mini 用 dataclass 复刻字段，字段名与真实一致。
"""
from __future__ import annotations

import contextvars
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Sequence

from .errors import GraphInterrupt

START = "__start__"
END = "__end__"

_NO_RESUME = object()

# 当前正在执行的 task 的中断上下文；interrupt() 从这里取 resume 值或抛出 GraphInterrupt
_interrupt_ctx: contextvars.ContextVar["TaskInterruptContext | None"] = contextvars.ContextVar(
    "mini_langgraph_interrupt_ctx", default=None
)


@dataclass
class Send:
    """动态派发：把 ``arg`` 作为输入直接投递给名为 ``node`` 的节点。

    真实侧 ``langgraph/types.py: class Send`` 字段为 node、arg；一个 Send 生成一个
    PregelTask，同一节点可被派发多次（并行 map-reduce 的基础）。
    """

    node: str
    arg: Any


@dataclass(repr=False)
class Command:
    """节点返回值里的控制指令（真实侧 ``langgraph.types.Command``）。

    - ``update``: 状态更新 dict（等价于普通返回 dict），None 表示无更新；
    - ``goto``: 跳转目标，str / Send / Sequence[str | Send]，给出 goto 后该节点的普通边与条件边不再求值；
    - ``resume``: 仅作为 **invoke/stream 的输入** 时生效，用于唤醒 interrupt 挂起的任务；
    - ``graph``: 子图跳转（mini 只记录字段，不实现跨图跳转）。
    """

    graph: str | None = None
    update: Any = None
    resume: Any = field(default=_NO_RESUME)
    goto: Any = ()

    def __repr__(self) -> str:
        parts = []
        if self.graph is not None:
            parts.append(f"graph={self.graph!r}")
        if self.update is not None:
            parts.append(f"update={self.update!r}")
        if self.resume is not _NO_RESUME:
            parts.append(f"resume={self.resume!r}")
        if self.goto:
            parts.append(f"goto={self.goto!r}")
        return f"Command({', '.join(parts)})"


@dataclass
class Interrupt:
    """interrupt() 抛出的载荷（真实侧字段：value、id、response_schema、when）。"""

    value: Any
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    response_schema: Any = None


@dataclass
class RetryPolicy:
    """最小重试策略（真实侧字段更多：retry_on、max_attempts、initial_interval、backoff_factor…）。"""

    max_attempts: int = 3
    retry_on: Any = Exception


@dataclass
class PregelTask:
    """get_state().tasks 的元素：描述「下一步要跑什么 / 为什么停住」。"""

    id: str
    name: str
    path: tuple = ()
    error: BaseException | None = None
    interrupts: tuple = ()
    state: Any = None
    result: Any = None


@dataclass
class StateSnapshot:
    """get_state() / get_state_history() 的返回对象。"""

    values: Any
    next: tuple = ()
    config: dict = field(default_factory=dict)
    metadata: dict | None = None
    created_at: str | None = None
    parent_config: dict | None = None
    tasks: tuple = ()
    interrupts: tuple = ()


class TaskInterruptContext:
    """一次节点执行内的中断上下文。

    - 首次执行（resume_values 为空）：第 i 次 interrupt() 直接抛 GraphInterrupt；
    - 恢复执行（resume_values 非空）：第 i 次 interrupt() 依次返回 resume_values[i]，
      超过已有 resume 数量的 interrupt() 重新抛 GraphInterrupt（节点里有多个中断点时会再次挂起）。
    """

    def __init__(self, resume_values: Sequence[Any] = (), interrupt_ids: Sequence[str] = ()):
        self.resume_values = list(resume_values)
        self.index = 0
        self.interrupt_ids = list(interrupt_ids)
        self.pending: list[Interrupt] = []

    def interrupt(self, value: Any) -> Any:
        i = self.index
        self.index += 1
        if i < len(self.resume_values):
            return self.resume_values[i]
        iid = self.interrupt_ids[i] if i < len(self.interrupt_ids) else uuid.uuid4().hex
        it = Interrupt(value=value, id=iid)
        self.pending.append(it)
        raise GraphInterrupt(it)


def set_interrupt_context(ctx: TaskInterruptContext | None):
    return _interrupt_ctx.set(ctx)


def reset_interrupt_context(token) -> None:
    _interrupt_ctx.reset(token)


def interrupt(value: Any) -> Any:
    """在节点内部调用：挂起图并把 ``value`` 交给调用方；恢复后返回 ``Command(resume=...)`` 的值。

    真实侧实现在 ``langgraph/types.py``：首次调用抛 GraphInterrupt，恢复时返回 resume 值；
    mini 用 ContextVar 传递当前任务的 resume 列表，语义一致。
    """
    ctx = _interrupt_ctx.get()
    if ctx is None:
        raise RuntimeError("interrupt() can only be called from inside a running graph node.")
    return ctx.interrupt(value)


__all__ = [
    "START", "END", "Send", "Command", "Interrupt", "interrupt", "RetryPolicy",
    "PregelTask", "StateSnapshot", "TaskInterruptContext",
]