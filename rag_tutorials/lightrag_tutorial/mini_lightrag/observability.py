"""可观测性记账：计数器、直方图、进度事件。

真实源码锚点
------------
- 真实 LightRAG 的进度与成本记账在 ``lightrag/pipeline_metrics.py``：抽取 /
  查询 token 用量、重试次数、文档进度百分比都通过指标对象上报；API 层
  ``lightrag/api/metrics.py`` 再暴露指标端点。

mini 简化点
-----------
- 指标全部存内存字典 / 列表；事件按记录顺序保留；快照键排序，确定性可断言。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

#: 事件类型常量（对应真实侧 pipeline 事件类别）。
EVENT_EXTRACTION = "extraction"
EVENT_RETRY = "retry"
EVENT_PROGRESS = "progress"
EVENT_QUERY = "query"
EVENT_DELETE = "delete"


@dataclass
class ProgressEvent:
    """进度事件记录。

    Attributes:
        event_type: 事件类别（``EVENT_*`` 之一）。
        doc_id: 关联文档编号（可空）。
        payload: 附加结构化信息。
        seq: 事件序号（引擎内递增，确定性）。
    """

    event_type: str
    doc_id: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    seq: int = 0


class Metrics:
    """内存指标收集器：计数器、直方图、事件流。"""

    def __init__(self) -> None:
        self.counters: Dict[str, int] = {}
        self.histogram: Dict[str, List[float]] = {}
        self.events: List[ProgressEvent] = []
        self._event_seq: int = 0

    def incr(self, name: str, value: int = 1) -> None:
        """计数器累加。"""
        self.counters[name] = self.counters.get(name, 0) + value

    def observe(self, name: str, value: float) -> None:
        """记录一个直方图样本（token 延迟 / 分数等）。"""
        self.histogram.setdefault(name, []).append(float(value))

    def record(self, event_type: str, doc_id: Optional[str] = None, **payload: Any) -> ProgressEvent:
        """记录一条事件，返回事件对象（含递增序号）。"""
        self._event_seq += 1
        # 事件进入列表后可被快照读取。
        event = ProgressEvent(
            event_type=event_type,
            doc_id=doc_id,
            payload=dict(payload),
            seq=self._event_seq,
        )
        self.events.append(event)
        return event

    def set_progress(self, doc_id: str, percent: int, stage: str) -> None:
        """记录文档进度百分比（对应真实侧进度回调事件）。"""
        percent = max(0, min(100, int(percent)))
        self.record(EVENT_PROGRESS, doc_id=doc_id, percent=percent, stage=stage)

    def counter(self, name: str) -> int:
        """读取计数器值（缺省 0）。"""
        return self.counters.get(name, 0)

    def histogram_stats(self, name: str) -> Dict[str, float]:
        """直方图样本数 / 均值 / 最大值快照。"""
        samples = self.histogram.get(name, [])
        if not samples:
            return {"count": 0, "mean": 0.0, "max": 0.0}
        return {
            "count": len(samples),
            "mean": round(sum(samples) / len(samples), 6),
            "max": max(samples),
        }

    def snapshot(self) -> Dict[str, Any]:
        """全量指标快照（计数器 / 直方图键排序，事件保留记录顺序）。"""
        return {
            "counters": dict(sorted(self.counters.items())),
            "histogram": {
                name: self.histogram_stats(name) for name in sorted(self.histogram.keys())
            },
            "events": [
                {
                    "seq": e.seq,
                    "event_type": e.event_type,
                    "doc_id": e.doc_id,
                    "payload": e.payload,
                }
                for e in self.events
            ],
        }
