# -*- coding: utf-8 -*-
"""tests/test_06_query_synthesize.py

覆盖 RAG 组成：
  - 组成 7 查询变换：HyDEQueryTransform（include_original 两种）、TransformQueryEngine、
    SubQuestionQueryEngine（解析 / 工具兜底 / source_nodes 去重 / metadata.sub_questions）
  - 组成 9 响应合成：PromptHelper.repack 分箱、get_response_synthesizer 未知 mode 抛
    ValueError、五种 mode 的 llm_calls / packs / 答案与 source_nodes、空节点
    "Empty Response"、RetrieverQueryEngine.query/retrieve、Response 字段

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - indices/query/query_transform/hyde.py / query_engine/transform_query_engine.py /
    query_engine/sub_question_query_engine.py
  - base/response/schema.py（Response）/ indices/prompt_helper.py（PromptHelper）/
    response_synthesizers/refine.py / compact_and_refine.py / tree_summarize.py /
    simple_summarize.py / accumulate.py / factory.py /
    query_engine/retriever_query_engine.py

对应 mini 模块：``mini_llamaindex.query`` / ``mini_llamaindex.synthesize``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    HyDEQueryTransform,
    MockLLM,
    NodeWithScore,
    PromptHelper,
    QueryBundle,
    Response,
    RetrieverQueryEngine,
    ScriptedLLM,
    SubQuestionQueryEngine,
    TextNode,
    TransformQueryEngine,
    get_response_synthesizer,
)
from mini_llamaindex.synthesize import (  # noqa: E402
    Accumulate,
    CompactAndRefine,
    Refine,
    SimpleSummarize,
    TreeSummarize,
)


def _nws(text: str, node_id: str) -> NodeWithScore:
    return NodeWithScore(node=TextNode(text=text, node_id=node_id), score=0.9)


def _nodes(n: int) -> list[NodeWithScore]:
    return [_nws(f"第 {i} 段成本测算正文内容。", f"n{i}") for i in range(n)]


# ───────────────────────────── 组成 9 · PromptHelper ─────────────────────────────


class TestPromptHelper(unittest.TestCase):

    def test_max_input_size(self):
        helper = PromptHelper(context_window=2048, num_output=256)
        self.assertEqual(helper.max_input_size, 2048 - 256)

    def test_single_box_when_fits(self):
        helper = PromptHelper(context_window=60, num_output=10)
        nodes = _nodes(2)
        boxes = helper.repack(nodes, _qa_template(), "查询")
        self.assertEqual(len(boxes), 1)

    def test_multiple_boxes_when_over_budget(self):
        helper = PromptHelper(context_window=20, num_output=4)
        nodes = [_nws("甲乙丙丁戊己庚辛壬癸" * 3, "a"),
                 _nws("子丑寅卯辰巳午未申酉" * 3, "b"),
                 _nws("金木水火土日月星光风" * 3, "c")]
        boxes = helper.repack(nodes, _qa_template(), "查询")
        self.assertGreaterEqual(len(boxes), 2)
        # 节点顺序保留，全部落箱
        flat = [n for box in boxes for n in box]
        self.assertEqual([n.node.node_id for n in flat], ["a", "b", "c"])

    def test_each_box_respects_budget(self):
        from mini_llamaindex.llms import count_tokens

        helper = PromptHelper(context_window=20, num_output=4)
        nodes = [_nws("甲乙丙丁戊己庚辛", "a"), _nws("子丑寅卯辰巳午未", "b")]
        boxes = helper.repack(nodes, _qa_template(), "查询")
        for box in boxes:
            context = "\n\n".join(n.node.get_content("llm") for n in box)
            prompt = _qa_template().format(context_str=context, query_str="查询")
            self.assertLessEqual(count_tokens(prompt), helper.max_input_size)


def _qa_template():
    from mini_llamaindex import PromptTemplate

    return PromptTemplate("Context: {context_str}\nQuery: {query_str}\nAnswer: ")


# ───────────────────────────── 组成 9 · 五种合成器 ─────────────────────────────


class TestSynthesizerFactory(unittest.TestCase):

    def test_unknown_mode_raises_value_error(self):
        with self.assertRaises(ValueError):
            get_response_synthesizer("no_such_mode", llm=ScriptedLLM(lambda _p: "x"))

    def test_five_modes_constructed(self):
        for mode in ("refine", "compact", "tree_summarize", "simple_summarize", "accumulate"):
            syn = get_response_synthesizer(mode, llm=ScriptedLLM(lambda _p: "x"))
            self.assertIsNotNone(syn)


class TestRefine(unittest.TestCase):

    def test_calls_equal_node_count(self):
        nodes = _nodes(3)
        llm = ScriptedLLM(lambda _p: "精炼答案")
        syn = Refine(llm=llm)
        resp = syn.synthesize(QueryBundle("成本查询"), nodes)
        self.assertEqual(resp.metadata["llm_calls"], 3)
        self.assertEqual([n.node.node_id for n in resp.source_nodes], ["n0", "n1", "n2"])
        self.assertEqual(resp.response, "精炼答案")

    def test_empty_nodes_empty_response(self):
        syn = Refine(llm=ScriptedLLM(lambda _p: "x"))
        resp = syn.synthesize(QueryBundle("q"), [])
        self.assertEqual(resp.response, "Empty Response")
        self.assertEqual(resp.source_nodes, [])


class TestCompactAndRefine(unittest.TestCase):

    def test_packs_and_calls(self):
        nodes = _nodes(2)
        llm = ScriptedLLM(lambda _p: "装箱答案")
        helper = PromptHelper(context_window=60, num_output=10)
        syn = CompactAndRefine(llm=llm, prompt_helper=helper)
        resp = syn.synthesize(QueryBundle("q"), nodes)
        self.assertEqual(resp.metadata["llm_calls"], 1)
        self.assertEqual(resp.metadata["packs"], 1)
        self.assertEqual([n.node.node_id for n in resp.source_nodes], ["n0", "n1"])

    def test_multiple_packs(self):
        llm = ScriptedLLM(lambda _p: "答案")
        helper = PromptHelper(context_window=16, num_output=4)
        syn = CompactAndRefine(llm=llm, prompt_helper=helper)
        nodes = [_nws("甲乙丙丁戊己", "a"), _nws("子丑寅卯辰巳", "b"), _nws("金木水火土", "c")]
        resp = syn.synthesize(QueryBundle("q"), nodes)
        self.assertGreaterEqual(resp.metadata["packs"], 2)
        self.assertEqual(resp.metadata["llm_calls"], resp.metadata["packs"])

    def test_empty_nodes(self):
        syn = CompactAndRefine(llm=ScriptedLLM(lambda _p: "x"))
        self.assertEqual(syn.synthesize(QueryBundle("q"), []).response, "Empty Response")


class TestTreeSummarize(unittest.TestCase):

    def test_four_nodes_calls_three(self):
        llm = ScriptedLLM(lambda _p: "合并摘要")
        syn = TreeSummarize(llm=llm)
        resp = syn.synthesize(QueryBundle("q"), _nodes(4))
        # 4 → 2 → 1：两轮共 3 次 LLM 调用
        self.assertEqual(resp.metadata["llm_calls"], 3)

    def test_single_node_one_call(self):
        llm = ScriptedLLM(lambda _p: "单节点摘要")
        syn = TreeSummarize(llm=llm)
        resp = syn.synthesize(QueryBundle("q"), _nodes(1))
        self.assertEqual(resp.metadata["llm_calls"], 1)

    def test_empty_nodes(self):
        syn = TreeSummarize(llm=ScriptedLLM(lambda _p: "x"))
        self.assertEqual(syn.synthesize(QueryBundle("q"), []).response, "Empty Response")


class TestSimpleSummarize(unittest.TestCase):

    def test_single_call(self):
        nodes = _nodes(3)
        llm = ScriptedLLM(lambda _p: "整体摘要")
        syn = SimpleSummarize(llm=llm)
        resp = syn.synthesize(QueryBundle("q"), nodes)
        self.assertEqual(resp.metadata["llm_calls"], 1)
        self.assertEqual([n.node.node_id for n in resp.source_nodes], ["n0", "n1", "n2"])

    def test_empty_nodes(self):
        syn = SimpleSummarize(llm=ScriptedLLM(lambda _p: "x"))
        self.assertEqual(syn.synthesize(QueryBundle("q"), []).response, "Empty Response")


class TestAccumulate(unittest.TestCase):

    def test_calls_equal_node_count(self):
        llm = ScriptedLLM(lambda _p: "逐节点答案")
        syn = Accumulate(llm=llm)
        resp = syn.synthesize(QueryBundle("q"), _nodes(3))
        self.assertEqual(resp.metadata["llm_calls"], 3)
        self.assertEqual(resp.response, "\n".join(["逐节点答案"] * 3))

    def test_empty_nodes(self):
        syn = Accumulate(llm=ScriptedLLM(lambda _p: "x"))
        self.assertEqual(syn.synthesize(QueryBundle("q"), []).response, "Empty Response")


# ───────────────────────────── 组成 7 · 查询变换 ─────────────────────────────


class TestHyDEQueryTransform(unittest.TestCase):

    def test_include_original_true(self):
        hyde = HyDEQueryTransform(ScriptedLLM(lambda _p: "假设的成本分析文档"), include_original=True)
        bundle = hyde.transform(QueryBundle("线束铜价多少"))
        self.assertEqual(bundle.embedding_strs, ["假设的成本分析文档", "线束铜价多少"])
        self.assertEqual(hyde.last_hypothetical_document, "假设的成本分析文档")

    def test_include_original_false(self):
        hyde = HyDEQueryTransform(ScriptedLLM(lambda _p: "假设文档"), include_original=False)
        bundle = hyde.transform(QueryBundle("原始问题"))
        self.assertEqual(bundle.embedding_strs, ["假设文档"])

    def test_last_hypothetical_stripped(self):
        hyde = HyDEQueryTransform(ScriptedLLM(lambda _p: "  假设文档  "))
        hyde.transform(QueryBundle("q"))
        self.assertEqual(hyde.last_hypothetical_document, "假设文档")


class _StubEngine:
    """桩查询引擎：固定返回指定答案与来源节点。"""

    def __init__(self, answer: str, source_nodes: list[NodeWithScore] | None = None) -> None:
        self.answer = answer
        self.source_nodes = source_nodes or []
        self.queries: list[str] = []
        # 对齐 QueryEngineTool：暴露 query_engine 属性供 duck typing 调用
        self.query_engine = self

    def query(self, query: str) -> Response:
        self.queries.append(query)
        return Response(response=self.answer, source_nodes=self.source_nodes, metadata={})


class TestTransformQueryEngine(unittest.TestCase):

    def test_delegates_and_attaches_metadata(self):
        inner = _StubEngine("底层答案")
        hyde = HyDEQueryTransform(ScriptedLLM(lambda _p: "假设文档"))
        engine = TransformQueryEngine(inner, hyde)
        resp = engine.query("线束成本")
        self.assertEqual(resp.response, "底层答案")
        self.assertEqual(resp.metadata["query_transform"], "HyDEQueryTransform")
        self.assertEqual(resp.metadata["hyde_document"], "假设文档")
        # 底层引擎收到的是原始查询串
        self.assertEqual(inner.queries, ["线束成本"])


class TestSubQuestionQueryEngine(unittest.TestCase):

    def _plan_and_summary(self, plan: str):
        calls = {"n": 0}

        def handler(prompt: str) -> str:
            calls["n"] += 1
            return plan if calls["n"] == 1 else "汇总后的最终答案"

        return ScriptedLLM(handler), calls

    def test_parses_sub_question_and_tool(self):
        engine_stub = _StubEngine("线束单价上浮 5%")
        llm, _ = self._plan_and_summary("线束铜价走势 | 成本引擎")
        engine = SubQuestionQueryEngine({"成本引擎": engine_stub}, llm=llm)
        resp = engine.query("线束成本如何？")
        self.assertEqual(resp.response, "汇总后的最终答案")
        self.assertEqual(resp.metadata["sub_questions"][0]["question"], "线束铜价走势")
        self.assertEqual(resp.metadata["sub_questions"][0]["tool"], "成本引擎")

    def test_unknown_tool_falls_back_to_first(self):
        engine_stub = _StubEngine("兜底答案")
        llm, _ = self._plan_and_summary("子问题 | 不存在的工具")
        engine = SubQuestionQueryEngine({"成本引擎": engine_stub}, llm=llm)
        resp = engine.query("问题")
        self.assertEqual(resp.metadata["sub_questions"][0]["tool"], "成本引擎")

    def test_source_nodes_dedup_by_id(self):
        shared = _nws("共享来源节点", "shared")
        engine_stub = _StubEngine("答案", source_nodes=[shared, shared])
        llm, _ = self._plan_and_summary("子问题 | 成本引擎")
        engine = SubQuestionQueryEngine({"成本引擎": engine_stub}, llm=llm)
        resp = engine.query("问题")
        self.assertEqual(len(resp.source_nodes), 1)
        self.assertEqual(resp.source_nodes[0].node.node_id, "shared")

    def test_unparseable_falls_back_to_single(self):
        engine_stub = _StubEngine("兜底")
        llm, _ = self._plan_and_summary("没有竖线的一行")
        engine = SubQuestionQueryEngine({"成本引擎": engine_stub}, llm=llm)
        resp = engine.query("原始问题")
        self.assertEqual(resp.metadata["sub_questions"][0]["question"], "原始问题")


# ───────────────────────────── 组成 9 · RetrieverQueryEngine ─────────────────────────────


class _StubRetriever:
    def __init__(self, nodes: list[NodeWithScore]) -> None:
        self._nodes = nodes

    def retrieve(self, query, filters=None):
        return list(self._nodes)


class TestRetrieverQueryEngine(unittest.TestCase):

    def _engine(self, nodes: list[NodeWithScore]) -> RetrieverQueryEngine:
        synthesizer = get_response_synthesizer("simple_summarize", llm=ScriptedLLM(lambda _p: "合成答案"))
        return RetrieverQueryEngine(retriever=_StubRetriever(nodes), response_synthesizer=synthesizer)

    def test_retrieve_returns_nodes(self):
        nodes = _nodes(2)
        engine = self._engine(nodes)
        retrieved = engine.retrieve("查询")
        self.assertEqual([n.node.node_id for n in retrieved], ["n0", "n1"])

    def test_query_returns_response_with_source_nodes(self):
        nodes = _nodes(2)
        engine = self._engine(nodes)
        resp = engine.query("查询")
        self.assertIsInstance(resp, Response)
        self.assertEqual([n.node.node_id for n in resp.source_nodes], ["n0", "n1"])
        self.assertEqual(resp.response, "合成答案")

    def test_empty_retrieval_empty_response(self):
        engine = self._engine([])
        resp = engine.query("查询")
        self.assertEqual(resp.response, "Empty Response")

    def test_response_fields(self):
        nodes = _nodes(1)
        resp = self._engine(nodes).query("查询")
        self.assertIn("llm_calls", resp.metadata)
        self.assertEqual(resp.source_nodes[0].node.node_id, "n0")


if __name__ == "__main__":
    unittest.main()
