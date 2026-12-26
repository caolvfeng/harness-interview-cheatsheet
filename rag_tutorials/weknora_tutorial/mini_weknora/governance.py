"""治理：审计日志、链路 Trace、用量计量、Langfuse 风格导出。

真实源码锚点
------------
- 审计记录：``internal/types/audit_log.go#L11-L60``（点分 action，如 ``rbac.member_added``）。
- Trace / 观测：真实侧对接 Langfuse 等外部追踪器；用量统计对应 token usage 落库。
- 任务耗时与慢任务对应 ``internal/application/service`` 下的计量逻辑。

mini 简化点
-----------
- 全部驻留内存；Trace 为 span 树（父子 span、属性、耗时用固定序数，不接真实时钟）。
- ``langfuse_export`` 输出本地 dict 列表，字段对齐 Langfuse trace/span 概念，不外发。
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional

from .entities import AuditRecord


class AuditLogger:
    """租户审计日志：只追加，按租户读取。"""

    def __init__(self) -> None:
        self._records: List[AuditRecord] = []
        self._seq = 0

    def log(
        self,
        tenant_id: str,
        actor: str,
        action: str,
        resource: str,
        detail: Optional[Dict[str, Any]] = None,
        result: str = "success",
    ) -> AuditRecord:
        self._seq += 1
        record = AuditRecord(
            id=f"audit-{self._seq}",
            tenant_id=tenant_id,
            actor=actor,
            action=action,
            resource=resource,
            detail=dict(detail or {}),
            result=result,
            created_seq=self._seq,
        )
        self._records.append(record)
        return record

    def list(self, tenant_id: str) -> List[AuditRecord]:
        return [r for r in self._records if r.tenant_id == tenant_id]


@dataclass
class _Span:
    name: str
    span_id: int
    parent_id: Optional[int]
    attrs: Dict[str, Any] = field(default_factory=dict)
    children: List[int] = field(default_factory=list)
    status: str = "ok"


class Tracer:
    """内存链路追踪器：span 树，支持上下文管理器。"""

    def __init__(self) -> None:
        self._spans: List[_Span] = []
        self._next_id = 0
        self._stack: List[int] = []

    @contextmanager
    def start_span(self, name: str, **attrs: Any) -> Iterator[_Span]:
        self._next_id += 1
        parent = self._stack[-1] if self._stack else None
        span = _Span(name=name, span_id=self._next_id, parent_id=parent, attrs=dict(attrs))
        self._spans.append(span)
        if parent is not None:
            self._spans[parent - 1].children.append(span.span_id)
        self._stack.append(span.span_id)
        try:
            yield span
        except Exception:
            span.status = "error"
            raise
        finally:
            self._stack.pop()

    def export(self) -> List[Dict[str, Any]]:
        """导出 span 列表（字典形式，确定性顺序）。"""
        return [
            {
                "span_id": s.span_id,
                "parent_id": s.parent_id,
                "name": s.name,
                "attrs": dict(s.attrs),
                "children": list(s.children),
                "status": s.status,
            }
            for s in self._spans
        ]


class UsageMeter:
    """按租户 / 模型累计 token 与调用次数。"""

    def __init__(self) -> None:
        self._tokens: Dict[tuple[str, str, str], int] = {}
        self._calls: Dict[tuple[str, str, str], int] = {}

    def record(self, tenant: str, model: str, kind: str, tokens: int) -> None:
        key = (tenant, model, kind)
        self._tokens[key] = self._tokens.get(key, 0) + max(tokens, 0)
        self._calls[key] = self._calls.get(key, 0) + 1

    def summary(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for (tenant, model, kind), tokens in sorted(self._tokens.items()):
            rows.append({
                "tenant": tenant,
                "model": model,
                "kind": kind,
                "tokens": tokens,
                "calls": self._calls.get((tenant, model, kind), 0),
            })
        return rows


def langfuse_export(tracer: Tracer) -> List[Dict[str, Any]]:
    """把 tracer 的 span 树导出为 Langfuse 风格 trace/span dict 列表。

    真实侧由服务端把 span 上报到 Langfuse；mini 仅生成本地结构，不外发。
    """
    spans = tracer.export()
    root = next((s for s in spans if s["parent_id"] is None), None)
    traces: List[Dict[str, Any]] = []
    if root is not None:
        traces.append({
            "trace_id": f"trace-{root['span_id']}",
            "name": root["name"],
            "spans": [s for s in spans],
        })
    return traces
