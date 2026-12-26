#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_23_observability_debug.py —— 第 23 章 可观测与调试：Tracer / Span、定位「哪一步慢、哪一步丢」

对应章节：第 23 章（可观测性）
真实源码：haystack/tracing/{tracer.py,logging_tracer.py}、haystack/core/pipeline/base.py（span 埋点）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_23_observability_debug.py

本章关键事实（实测 3.6.0）：
  1. 真实侧通过全局开关启用：tracing.enable_tracing(tracer) / tracing.disable_tracing()；
     Tracer 是抽象基类，必须实现 trace(operation_name, tags, parent_span) 上下文管理器与 current_span()；
     Span 是抽象类（可 dataclass 继承，实现 set_tag）。
  2. 真实侧一次 pipeline.run 产生 span：haystack.pipeline.run（1 个）+ haystack.component.run（每组件 1 个/每次 visit）。
     component span 的 tags 含 haystack.component.name / type / visits / input_spec / output_spec 等。
  3. mini 侧：pipeline.set_tracer(tracer)（实例级），LoggingTracer 把 span 存内存 self.logs，
     操作名同样是 haystack.pipeline.run / haystack.component.run，但 tags 只有 name/type（简化）。
  4. 可观测的用法：按 span 计数发现「组件被重复 visit」「某组件耗时占大头」「异常发生在哪个组件」。
"""
from __future__ import annotations

import dataclasses
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, build_real_store, r6  # noqa: E402

from mini_haystack import (  # noqa: E402
    InMemoryBM25Retriever, LoggingTracer, Pipeline, PromptBuilder, Tracer,
    component,
)


@component
class SlowRetriever:
    """故意慢 15ms 的组件，用来演示按组件汇总耗时。"""

    def __init__(self, inner_pipeline: Pipeline, sleep_s: float = 0.015):
        self.inner = inner_pipeline
        self.sleep_s = sleep_s

    @component.output_types(documents=list)
    def run(self, query: str):
        time.sleep(self.sleep_s)
        return {"documents": []}


class TimingTracer(Tracer):
    """自定义 Tracer：按组件名累计耗时，模拟导出到 OpenTelemetry 之前的内存聚合。"""

    def __init__(self):
        super().__init__()
        self.logs = []
        self.by_component: dict[str, dict[str, float]] = {}

    def _on_span_end(self, span):
        self.logs.append(span)
        if span.operation_name == "haystack.component.run":
            name = span.tags.get("haystack.component.name", "?")
            slot = self.by_component.setdefault(name, {"count": 0.0, "total_ms": 0.0})
            slot["count"] += 1
            slot["total_ms"] = round(slot["total_ms"] + span.duration_ms, 3)


def build_mini_pipeline() -> Pipeline:
    from _support import build_mini_store

    store, _n = build_mini_store(dim=16)
    p = Pipeline()
    p.add_component("bm25", InMemoryBM25Retriever(store, top_k=3))
    p.add_component("prompt", PromptBuilder(template="问：{{ query }}\n{% for d in documents %}- {{ d.content }}\n{% endfor %}", required_variables=["query", "documents"]))
    p.connect("bm25.documents", "prompt.documents")
    return p


def main() -> None:
    section("1. 挂上 LoggingTracer：一次 2 组件 run 的 span 全景")
    p = build_mini_pipeline()
    tr = LoggingTracer()
    p.set_tracer(tr)
    res = p.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})
    kv("结果顶层键（叶子）", sorted(res.keys()))
    kv("span 总数", len(tr.logs))
    kv("按 operation 计数", {op: v["count"] for op, v in tr.content().items()})
    comp_spans = [s for s in tr.logs if s.operation_name == "haystack.component.run"]
    kv("组件 span 的 (name, type)", [(s.tags["haystack.component.name"], s.tags["haystack.component.type"]) for s in comp_spans])
    kv("pipeline span 的 tags 键", sorted(next(s for s in tr.logs if s.operation_name == "haystack.pipeline.run").tags.keys()))

    section("2. 自定义 TimingTracer：按组件累计次数与耗时（耗时只打印量级，不入断言）")
    tt = TimingTracer()
    p.set_tracer(tt)
    p.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})
    kv("按组件统计 count", {k: int(v["count"]) for k, v in tt.by_component.items()})
    kv("按组件统计 total_ms > 0", {k: (r6(v["total_ms"]) or 0) > 0 for k, v in tt.by_component.items()})
    slow = Pipeline()
    slow.add_component("slow", SlowRetriever(p))
    slow.add_component("bm25", InMemoryBM25Retriever(build_mini_pipeline().get_component("bm25").document_store, top_k=1))
    tt2 = TimingTracer()
    slow.set_tracer(tt2)
    slow.run({"slow": {"query": "铜价 线束"}, "bm25": {"query": "铜价"}})
    kv("慢组件识别：耗时最大的组件", max(tt2.by_component.items(), key=lambda kv_: kv_[1]["total_ms"])[0])

    section("3. 错误路径：组件抛错时 span 仍被记录（finally 里收尾），且错误能被定位到组件名")
    @component
    class Boom:
        def run(self, text: str):
            raise ValueError("boom: 线束报价字段缺失")

    pb = Pipeline()
    pb.add_component("boom", Boom())
    tb = LoggingTracer()
    pb.set_tracer(tb)
    try:
        pb.run({"boom": {"text": "x"}})
    except Exception as e:
        kv("异常类型与外层文案", f"{type(e).__name__}: {str(e).splitlines()[0]}")
        kv("根因", str(e.__cause__))
    kv("出错的 span 也被收进 logs", [(s.operation_name, s.tags.get("haystack.component.name")) for s in tb.logs])

    section("4. 关闭追踪：set_tracer(None) 后不再产生 span")
    p.set_tracer(None)
    before = len(tr.logs)
    p.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})
    kv("关闭后 logs 增量", len(tr.logs) - before)

    section("5. 真实侧对照（haystack 3.6.0）：tracing.enable_tracing(tracer) + 全局开关")
    if real_available():
        from haystack import Document, Pipeline as RPipeline, tracing
        from haystack.components.builders import PromptBuilder as RPromptBuilder
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25
        from haystack.tracing import Span, Tracer as RTracer

        @dataclasses.dataclass
        class RecSpan(Span):
            operation_name: str
            tags: dict = dataclasses.field(default_factory=dict)

            def set_tag(self, key, value):
                self.tags[key] = value

        class RecTracer(RTracer):
            def __init__(self):
                self.logs = []
                self._cur = None

            def current_span(self):
                return self._cur

            @contextmanager
            def trace(self, operation_name, tags=None, parent_span=None):
                sp = RecSpan(operation_name, dict(tags or {}))
                prev = self._cur
                self._cur = sp
                self.logs.append(sp)
                try:
                    yield sp
                finally:
                    self._cur = prev

        rstore, _n = build_real_store(dim=16)
        rp = RPipeline()
        rp.add_component("bm25", RBM25(document_store=rstore, top_k=3))
        rp.add_component("prompt", RPromptBuilder(template="问：{{ query }}\n{% for d in documents %}- {{ d.content }}\n{% endfor %}", required_variables=["query", "documents"]))
        rp.connect("bm25.documents", "prompt.documents")
        rec = RecTracer()
        tracing.enable_tracing(rec)
        rp.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})
        tracing.disable_tracing()
        kv("真实侧 span 总数", len(rec.logs))
        kv("真实侧按 operation 计数", {op: sum(1 for s in rec.logs if s.operation_name == op) for op in dict.fromkeys(s.operation_name for s in rec.logs)})
        kv("真实侧组件 span (name, type)", [(s.tags.get("haystack.component.name"), s.tags.get("haystack.component.type")) for s in rec.logs if s.operation_name == "haystack.component.run"])
        kv("真实侧 component span 的 tags 键（多出 input_spec/visits 等）", sorted(next(s for s in rec.logs if s.operation_name == "haystack.component.run").tags.keys()))
        kv("真实侧 pipeline span 的 tags 键", sorted(next(s for s in rec.logs if s.operation_name == "haystack.pipeline.run").tags.keys()))

        rec2 = RecTracer()
        tracing.enable_tracing(rec2)
        tracing.disable_tracing()
        rp.run({"bm25": {"query": "铜"}, "prompt": {"query": "铜"}})
        kv("真实侧 disable_tracing() 后 span 数", len(rec2.logs))
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：一次 2 组件 run 有 1 个 pipeline span + 2 个 component span", len(tr.logs) == 3 and sum(1 for s in tr.logs if s.operation_name == "haystack.pipeline.run") == 1)
    kv("断言：按组件计数 bm25/prompt 各 1 次", {k: int(v["count"]) for k, v in tt.by_component.items()} == {"bm25": 1, "prompt": 1})
    kv("断言：慢组件耗时占大头", (max(tt2.by_component.items(), key=lambda kv_: kv_[1]["total_ms"])[0]) == "slow")
    kv("断言：出错组件也会留下 span", any(s.tags.get("haystack.component.name") == "boom" for s in tb.logs))


if __name__ == "__main__":
    main()