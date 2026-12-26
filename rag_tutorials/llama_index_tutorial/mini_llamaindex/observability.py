"""observability.py —— RAG 组成 12（可观测 Observability）。

对应真实源码（实体在独立包 ``llama-index-instrumentation``，core 层再导出）：
- llama_index/instrumentation/dispatcher.py        —— Dispatcher 全局分发器
- llama_index/instrumentation/event_handlers/types.py —— EventHandler 契约
- llama_index/instrumentation/span.py               —— Span 数据类
- llama_index/core/instrumentation/                 —— core 层再导出

mini 版简化：
- 真实 instrumentation 支持 span 层级树、异步事件流、第三方 exporter（OTel 等）与
  事件类型枚举；mini 版只做进程内同步分发：Dispatcher 持有 handler 列表，``ctx()``
  生成 Span 并在退出时 emit；
- 真实 trace_id / span_id 由上下文与采样策略决定，mini 版用 uuid4 hex；
- 真实 Dispatcher 不缓存 span，由各 handler 自行收集；mini 版 Dispatcher 同时保留
  一份已 emit span 列表便于教学观察。
"""
from __future__ import annotations

import uuid
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class Span:
    """一次可观测事件的跨度记录（对齐 ``instrumentation/span.py`` 的 Span）。"""

    name: str
    event_type: str
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    attributes: dict = field(default_factory=dict)


class EventHandler:
    """事件处理器契约（对齐 ``event_handlers/types.py`` 的 BaseEventHandler）。"""

    def handle(self, span: Span) -> None:
        """子类覆盖：处理一条 span。默认空实现。"""
        return None


class InMemorySpanHandler(EventHandler):
    """进程内收集 span 的处理器（教学默认实现）。"""

    def __init__(self) -> None:
        self.spans: list[Span] = []

    def handle(self, span: Span) -> None:
        self.spans.append(span)


class _SpanContext(AbstractContextManager["Span"]):
    """``Dispatcher.ctx()`` 返回的上下文管理器：进入建 span，退出 emit。"""

    def __init__(self, dispatcher: "Dispatcher", event_type: str, name: str,
                 attributes: dict[str, Any]) -> None:
        self._dispatcher = dispatcher
        self._event_type = event_type
        self._name = name
        self._attributes = attributes
        self.span: Optional[Span] = None

    def __enter__(self) -> Span:
        parent = self._dispatcher._active[-1] if self._dispatcher._active else None
        trace_id = parent.trace_id if parent else uuid.uuid4().hex
        span_id = uuid.uuid4().hex
        parent_span_id = parent.span_id if parent else None
        self.span = Span(
            name=self._name,
            event_type=self._event_type,
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            attributes=dict(self._attributes),
        )
        self._dispatcher._active.append(self.span)
        return self.span

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        self._dispatcher._active.pop()
        assert self.span is not None
        self._dispatcher.emit(self.span)
        return False


class Dispatcher:
    """全局事件分发器（对齐 ``instrumentation/dispatcher.py`` 的 Dispatcher）。"""

    def __init__(self) -> None:
        self.event_handlers: list[EventHandler] = []
        self._spans: list[Span] = []
        self._active: list[Span] = []

    def add_event_handler(self, handler: EventHandler) -> None:
        """注册一个事件处理器。"""
        self.event_handlers.append(handler)

    def emit(self, span: Span) -> None:
        """把 span 发给全部处理器，并记入内部 span 列表。"""
        self._spans.append(span)
        for handler in self.event_handlers:
            handler.handle(span)

    def ctx(self, event_type: str, name: str, **attributes: Any) -> _SpanContext:
        """上下文管理器：进入生成 Span，退出时 emit（自动带父子关系）。"""
        return _SpanContext(self, event_type, name, attributes)

    @property
    def spans(self) -> list[Span]:
        """已 emit 的 span 列表（副本）。"""
        return list(self._spans)


# ───────────────────────────── 全局单例 ─────────────────────────────

_dispatcher: Optional[Dispatcher] = None


def get_dispatcher() -> Dispatcher:
    """返回全局唯一 Dispatcher（懒加载）。"""
    global _dispatcher
    if _dispatcher is None:
        _dispatcher = Dispatcher()
    return _dispatcher


def reset_dispatcher() -> None:
    """重置全局 Dispatcher（下一次 ``get_dispatcher()`` 新建实例）。"""
    global _dispatcher
    _dispatcher = None
