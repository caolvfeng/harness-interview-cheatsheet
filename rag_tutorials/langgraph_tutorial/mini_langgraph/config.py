# -*- coding: utf-8 -*-
"""mini_langgraph.config —— 运行期上下文：get_stream_writer / get_config / Runtime。

真实侧 ``langgraph/config.py`` 提供 ``get_store``、``get_stream_writer``、``get_config`` 等
（基于 configurable 注入）。mini 用 ContextVar 在每次 task 执行前绑定 writer 与 config。
"""
from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from typing import Any, Callable

_writer_ctx: contextvars.ContextVar["Callable[[Any], None] | None"] = contextvars.ContextVar("mini_lg_writer", default=None)
_config_ctx: contextvars.ContextVar["dict | None"] = contextvars.ContextVar("mini_lg_config", default=None)
_store_ctx: contextvars.ContextVar["Any"] = contextvars.ContextVar("mini_lg_store", default=None)


def _noop_writer(_value: Any) -> None:
    return None


def get_stream_writer() -> Callable[[Any], None]:
    """节点内调用：返回一个写入函数，``writer(x)`` 会以 ``stream_mode="custom"`` 发出 ``x``。

    真实侧在非 streaming 上下文中返回 no-op writer；``stream(..., stream_mode="custom")`` 时
    才真正产出。mini 同样在非流式调用时给 no-op。
    """
    w = _writer_ctx.get()
    return w if w is not None else _noop_writer


def get_config() -> dict:
    """节点内调用：拿到当前 task 的 config（含 configurable / recursion_limit）。"""
    return _config_ctx.get() or {}


def get_store() -> Any:
    return _store_ctx.get()


@dataclass
class Runtime:
    """节点函数的可选第二参数（形参名必须叫 ``runtime``）。

    真实侧 ``langgraph.runtime.Runtime`` 字段：context、store、stream_writer、previous、execution_info 等；
    mini 提供 context / store / stream_writer / config / task_id 五个核心字段。
    """

    context: Any = None
    store: Any = None
    stream_writer: Callable[[Any], None] = _noop_writer
    config: dict = field(default_factory=dict)
    task_id: str = ""

    @property
    def _execution_info(self):
        return {"task_id": self.task_id}


def set_runtime_context(writer, config, store):
    t1 = _writer_ctx.set(writer)
    t2 = _config_ctx.set(config)
    t3 = _store_ctx.set(store)
    return (t1, t2, t3)


def reset_runtime_context(tokens) -> None:
    t1, t2, t3 = tokens
    _writer_ctx.reset(t1)
    _config_ctx.reset(t2)
    _store_ctx.reset(t3)


__all__ = ["get_stream_writer", "get_config", "get_store", "Runtime"]