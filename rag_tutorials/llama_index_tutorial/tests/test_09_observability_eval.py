# -*- coding: utf-8 -*-
"""tests/test_09_observability_eval.py

覆盖 RAG 组成 12：
  - 可观测：get_dispatcher / reset_dispatcher / InMemorySpanHandler、嵌套 span 的
    parent_span_id 与 trace_id、一次 as_query_engine().query() 的 span 序列
    （retrieval → llm.complete → synthesis）、五种合成都产生 synthesis span
  - 评测：FaithfulnessEvaluator / RelevancyEvaluator YES/NO、RetrieverEvaluator
    hit_rate / mrr

对应真实源码（llama-index-core 0.14.27）：
  - instrumentation/dispatcher.py / event_handlers/types.py / span.py（实体在
    llama-index-instrumentation 包，core 层再导出）
  - evaluation/faithfulness.py / evaluation/relevancy.py /
    evaluation/retrieval/retriever_eval.py

对应 mini 模块：``mini_llamaindex.observability`` / ``mini_llamaindex.evaluation``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    Document,
    FaithfulnessEvaluator,
    InMemorySpanHandler,
    MockEmbedding,
    NodeWithScore,
    RelevancyEvaluator,
    Response,
    RetrieverEvaluator,
    ScriptedLLM,
    TextNode,
    VectorStoreIndex,
    get_dispatcher,
    get_response_synthesizer,
    reset_dispatcher,
)
from mini_llamaindex.synthesize import (  # noqa: E402
    Accumulate,
    CompactAndRefine,
    Refine,
    SimpleSummarize,
    TreeSummarize,
)


_CORPUS = [
    "线束选型：铜价每上涨 10%，低压线束单价上浮 4% 到 6%。",
    "铝合金冲压件比钢板件轻 30%，材料单价高约 20%。",
    "比价前先对齐料号、税费与年降条款。",
]


def _nodes(n: int = 2) -> list[NodeWithScore]:
    return [NodeWithScore(node=TextNode(text=f"第 {i} 段成本正文。", node_id=f"n{i}"),
                          score=0.9) for i in range(n)]


# ───────────────────────────── 组成 12 · Dispatcher / Span ─────────────────────────────


class TestDispatcher(unittest.TestCase):

    def tearDown(self) -> None:
        reset_dispatcher()

    def test_get_dispatcher_singleton(self):
        self.assertIs(get_dispatcher(), get_dispatcher())

    def test_reset_dispatcher_new_instance(self):
        first = get_dispatcher()
        reset_dispatcher()
        self.assertIsNot(first, get_dispatcher())

    def test_in_memory_handler_collects(self):
        handler = InMemorySpanHandler()
        dispatcher = get_dispatcher()
        dispatcher.add_event_handler(handler)
        with dispatcher.ctx("test", "manual"):
            pass
        self.assertEqual(len(handler.spans), 1)
        self.assertEqual(handler.spans[0].event_type, "test")

    def test_nested_span_parent_and_trace(self):
        dispatcher = get_dispatcher()
        with dispatcher.ctx("outer", "outer") as outer:
            with dispatcher.ctx("inner", "inner") as inner:
                pass
        self.assertEqual(inner.parent_span_id, outer.span_id)
        self.assertEqual(inner.trace_id, outer.trace_id)
        self.assertIsNone(outer.parent_span_id)

    def test_span_attributes_recorded(self):
        dispatcher = get_dispatcher()
        with dispatcher.ctx("manual", "manual", k=1):
            pass
        span = dispatcher.spans[-1]
        self.assertEqual(span.attributes, {"k": 1})


class TestQueryEngineSpanSequence(unittest.TestCase):

    def setUp(self) -> None:
        reset_dispatcher()
        self.index = VectorStoreIndex.from_documents(
            [Document(text=t, metadata={}, node_id=f"d{i}") for i, t in enumerate(_CORPUS)],
            embed_model=MockEmbedding(16),
        )
        self.engine = self.index.as_query_engine(
            response_synthesizer=get_response_synthesizer(
                "simple_summarize", llm=ScriptedLLM(lambda _p: "合成答案")
            )
        )

    def tearDown(self) -> None:
        reset_dispatcher()

    def test_span_sequence_retrieval_llm_synthesis(self):
        self.engine.query("线束 铜价 单价")
        types = [s.event_type for s in get_dispatcher().spans]
        self.assertIn("retrieval", types)
        self.assertIn("llm.complete", types)
        self.assertIn("synthesis", types)
        # 顺序：retrieval 先于 llm.complete，llm.complete 先于 synthesis
        self.assertLess(types.index("retrieval"), types.index("llm.complete"))
        self.assertLess(types.index("llm.complete"), types.index("synthesis"))

    def test_every_span_has_trace_and_span_id(self):
        self.engine.query("铝合金 材料")
        spans = get_dispatcher().spans
        for span in spans:
            self.assertTrue(span.trace_id)
            self.assertTrue(span.span_id)
        # span_id 互不相同
        self.assertEqual(len({s.span_id for s in spans}), len(spans))


class TestSynthesisSpans(unittest.TestCase):

    def tearDown(self) -> None:
        reset_dispatcher()

    def _has_synthesis(self, synthesizer) -> bool:
        reset_dispatcher()
        synthesizer.synthesize(
            type("Q", (), {"query_str": "q"})(), _nodes(2)
        )
        return any(s.event_type == "synthesis" for s in get_dispatcher().spans)

    def test_five_modes_emit_synthesis_span(self):
        llm = ScriptedLLM(lambda _p: "答")
        modes = [
            Refine(llm=llm),
            CompactAndRefine(llm=llm),
            TreeSummarize(llm=llm),
            SimpleSummarize(llm=llm),
            Accumulate(llm=llm),
        ]
        for syn in modes:
            self.assertTrue(self._has_synthesis(syn), f"{type(syn).__name__} 缺 synthesis span")


# ───────────────────────────── 组成 12 · Evaluation ─────────────────────────────


def _response(answer: str, source_text: str = "上下文内容") -> Response:
    return Response(
        response=answer,
        source_nodes=[NodeWithScore(node=TextNode(text=source_text, node_id="s1"), score=0.9)],
        metadata={},
    )


class TestFaithfulnessEvaluator(unittest.TestCase):

    def test_yes_passing(self):
        ev = FaithfulnessEvaluator(ScriptedLLM(lambda _p: "YES"))
        result = ev.evaluate_response("问题", _response("由上下文支持的答案"))
        self.assertTrue(result["passing"])
        self.assertEqual(result["score"], 1.0)
        self.assertEqual(result["query"], "问题")

    def test_no_not_passing(self):
        ev = FaithfulnessEvaluator(ScriptedLLM(lambda _p: "NO"))
        result = ev.evaluate_response("问题", _response("上下文之外的答案"))
        self.assertFalse(result["passing"])
        self.assertEqual(result["score"], 0.0)
        self.assertIn("feedback", result)


class TestRelevancyEvaluator(unittest.TestCase):

    def test_yes_passing(self):
        ev = RelevancyEvaluator(ScriptedLLM(lambda _p: "YES"))
        result = ev.evaluate_response("线束成本", _response("回答了线束成本"))
        self.assertTrue(result["passing"])
        self.assertEqual(result["score"], 1.0)

    def test_no_not_passing(self):
        ev = RelevancyEvaluator(ScriptedLLM(lambda _p: "NO"))
        result = ev.evaluate_response("线束成本", _response("答非所问"))
        self.assertFalse(result["passing"])
        self.assertEqual(result["score"], 0.0)


class _StubRetriever:
    def __init__(self, nodes: list[NodeWithScore]) -> None:
        self._nodes = nodes

    def retrieve(self, query: str, filters=None) -> list[NodeWithScore]:
        return list(self._nodes)


class TestRetrieverEvaluator(unittest.TestCase):

    def test_hit_rate_and_mrr_rank_one(self):
        nodes = [NodeWithScore(node=TextNode(text="x", node_id="target"), score=0.9)]
        evaluator = RetrieverEvaluator(_StubRetriever(nodes))
        result = evaluator.evaluate_queries([
            {"query": "命中查询", "expected_ids": ["target"]},
        ])
        self.assertEqual(result["metrics"]["hit_rate"], 1.0)
        self.assertEqual(result["metrics"]["mrr"], 1.0)
        self.assertEqual(result["individual_results"][0]["hit_rate"], 1.0)

    def test_miss_zero(self):
        nodes = [NodeWithScore(node=TextNode(text="x", node_id="other"), score=0.9)]
        evaluator = RetrieverEvaluator(_StubRetriever(nodes))
        result = evaluator.evaluate_queries([
            {"query": "未命中", "expected_ids": ["target"]},
        ])
        self.assertEqual(result["metrics"]["hit_rate"], 0.0)
        self.assertEqual(result["metrics"]["mrr"], 0.0)

    def test_mixed_queries_average(self):
        hit = [NodeWithScore(node=TextNode(text="x", node_id="target"), score=0.9)]
        miss = [NodeWithScore(node=TextNode(text="y", node_id="other"), score=0.8)]
        evaluator = RetrieverEvaluator(_StubRetriever(hit + miss))
        result = evaluator.evaluate_queries([
            {"query": "q1", "expected_ids": ["target"]},
            {"query": "q2", "expected_ids": ["absent"]},
        ])
        self.assertEqual(result["metrics"]["hit_rate"], 0.5)
        self.assertEqual(result["metrics"]["mrr"], 0.5)

    def test_mrr_rank_two(self):
        nodes = [
            NodeWithScore(node=TextNode(text="a", node_id="other"), score=0.9),
            NodeWithScore(node=TextNode(text="b", node_id="target"), score=0.8),
        ]
        evaluator = RetrieverEvaluator(_StubRetriever(nodes))
        result = evaluator.evaluate_queries([
            {"query": "q", "expected_ids": ["target"]},
        ])
        self.assertEqual(result["metrics"]["hit_rate"], 1.0)
        self.assertAlmostEqual(result["metrics"]["mrr"], 0.5)


if __name__ == "__main__":
    unittest.main()
