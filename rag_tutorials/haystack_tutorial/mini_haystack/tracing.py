"""mini_haystack/tracing.py —— 极简追踪：Tracer 基类 + LoggingTracer（收集 span 到内存列表）。

对齐真实 haystack 3.6.0 ``haystack.tracing.tracer.Tracer`` 的「context manager span」接口形状：
- ``tracer.span("pipeline.run")`` 返回上下文管理器；``set_content`` 记录输入输出摘要；
- ``LoggingTracer`` 把所有 span 收进 ``self.logs``（真实侧是打到 logger），便于离线断言与快照。

mini 的简化：没有 proxy tag、没有 OpenTelemetry exporter、不接入组件内部自动打点（由 Pipeline 手动埋点）。
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Iterator


class Span:
    def __init__(self, operation_name: str, tags: dict[str, Any] | None = None) -> None:
        self.operation_name = operation_name
        self.tags: dict[str, Any] = {"haystack.component.name": operation_name}
        if tags:
            self.tags.update(tags)
        self.duration_ms: float = 0.0
        self._start = 0.0

    def set_tag(self, key: str, value: Any) -> None:
        self.tags[key] = value

    def set_content_tag(self, key: str, value: Any) -> None:
        self.tags[key] = value


class Tracer:
    def __init__(self) -> None:
        self.enabled = True
        self.current_span: Span | None = None

    def set_current_span(self, span: Span | None) -> None:
        self.current_span = span

    @contextmanager
    def span(self, operation_name: str, tags: dict[str, Any] | None = None) -> Iterator[Span]:
        span = Span(operation_name, tags)
        span._start = time.perf_counter()
        previous = self.current_span
        self.current_span = span
        try:
            yield span
        finally:
            span.duration_ms = (time.perf_counter() - span._start) * 1000.0
            self.current_span = previous
            self._on_span_end(span)

    def _on_span_end(self, span: Span) -> None:  # pragma: no cover - 子类扩展点
        return None


class LoggingTracer(Tracer):
    """把 span 记在内存列表里（真实侧 LoggingTracer 打印到 logger）。"""

    def __init__(self) -> None:
        super().__init__()
        self.logs: list[Span] = []

    def _on_span_end(self, span: Span) -> None:
        self.logs.append(span)

    def content(self) -> dict[str, Any]:
        """把 span 列表压成「操作名 -> 计数 / 标签」的确定性摘要，便于快照比对（剔除耗时）。"""
        summary: dict[str, Any] = {}
        for s in self.logs:
            key = s.operation_name
            entry = summary.setdefault(key, {"count": 0, "tags": []})
            entry["count"] += 1
            entry["tags"].append({k: v for k, v in sorted(s.tags.items())})
        return summary