# -*- coding: utf-8 -*-
"""tests/test_05_retrievers_postprocessors.py

覆盖 RAG 组成：
  - 组成 6 检索器：VectorIndexRetriever（top_k / score 排序 / filters 覆盖）、
    SummaryIndexRetriever、KeywordTableRetriever、aretrieve 与 retrieve 一致
  - 组成 7 高级检索器：RouterRetriever + LLMSingleSelector（ScriptedLLM 返 "1"/"2"）、
    QueryFusionRetriever（RRF / relative_score / simple、num_queries）、
    AutoMergingRetriever（simple_ratio_thresh 合并与不合并两条路径）、RecursiveRetriever
  - 组成 8 后处理器：Similarity / Keyword / MetadataReplacement / LLMRerank 四种与
    apply_postprocessors 顺序

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - indices/vector_store/retrievers/retriever.py / indices/list/retrievers.py /
    indices/keyword_table/retrievers.py / retrievers/router_retriever.py /
    retrievers/fusion_retriever.py / retrievers/auto_merging_retriever.py /
    retrievers/recursive_retriever.py / selectors/llm_selectors.py
  - postprocessor/node.py / postprocessor/metadata_replacement.py / postprocessor/llm_rerank.py

对应 mini 模块：``mini_llamaindex.retrievers`` / ``mini_llamaindex.postprocessors``。
"""
from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    AutoMergingRetriever,
    Document,
    KeywordTableIndex,
    KeywordTableRetriever,
    LLMRerank,
    LLMSingleSelector,
    MetadataFilter,
    MetadataFilters,
    MockEmbedding,
    NodeRelationship,
    NodeWithScore,
    QueryBundle,
    QueryFusionRetriever,
    RelatedNodeInfo,
    RecursiveRetriever,
    RouterRetriever,
    ScriptedLLM,
    SimilarityPostprocessor,
    StorageContext,
    SummaryIndex,
    SummaryIndexRetriever,
    TextNode,
    VectorStoreIndex,
    VectorIndexRetriever,
    apply_postprocessors,
)
from mini_llamaindex.postprocessors import (  # noqa: E402
    KeywordNodePostprocessor,
    MetadataReplacementPostProcessor,
)
from mini_llamaindex.retrievers import BaseRetriever  # noqa: E402


# ───────────────────────────── 语料与辅助 ─────────────────────────────


_V_CORPUS = [
    Document(text="线束选型：铜价每上涨 10%，低压线束单价上浮 4% 到 6%。",
             metadata={"cat": "线束"}),
    Document(text="铝合金冲压件比钢板件轻 30%，材料单价高约 20%。",
             metadata={"cat": "材料"}),
    Document(text="比价前先对齐料号、税费与年降条款。",
             metadata={"cat": "采购"}),
    Document(text="连接器报价随铜价波动明显。",
             metadata={"cat": "连接器"}),
]

_K_CORPUS = [
    Document(text="电机控制器功率半导体选型。", metadata={"cat": "电控"}),
    Document(text="线束走向与接插件布置。", metadata={"cat": "线束"}),
]


def _vector_index(corpus) -> VectorStoreIndex:
    return VectorStoreIndex.from_documents(corpus, embed_model=MockEmbedding(16))


# ───────────────────────────── 组成 6 · 基础检索器 ─────────────────────────────


class TestVectorIndexRetriever(unittest.TestCase):

    def setUp(self) -> None:
        self.index = _vector_index(_V_CORPUS)
        self.retriever = self.index.as_retriever(similarity_top_k=2)

    def test_top_k_and_score_order(self):
        hits = self.retriever.retrieve("线束 铜价 单价")
        self.assertEqual(len(hits), 2)
        scores = [h.score for h in hits]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_query_bundle_input(self):
        bundle = QueryBundle(query_str="铝合金 轻量化 材料")
        hits = self.retriever.retrieve(bundle)
        self.assertGreaterEqual(len(hits), 1)

    def test_filters_override_at_call(self):
        cat_filter = MetadataFilters([MetadataFilter("cat", "连接器")])
        hits = self.retriever.retrieve("连接器 铜价", filters=cat_filter)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].node.metadata["cat"], "连接器")

    def test_retriever_backfills_full_node_from_docstore(self):
        hits = self.retriever.retrieve("线束 铜价")
        for h in hits:
            # 回填后节点应带 docstore 里的完整 metadata
            self.assertIn("cat", h.node.metadata)

    def test_aretrieve_matches_retrieve(self):
        sync = self.retriever.retrieve("线束 铜价")
        async_result = asyncio.run(self.retriever.aretrieve("线束 铜价"))
        self.assertEqual([h.node.node_id for h in async_result],
                         [h.node.node_id for h in sync])

    def test_retrieve_unknown_query_returns_top_k(self):
        hits = self.retriever.retrieve("完全无关的天文物理术语")
        self.assertEqual(len(hits), 2)


class TestSummaryIndexRetriever(unittest.TestCase):

    def test_returns_all_nodes_none_score(self):
        index = SummaryIndex.from_documents(_V_CORPUS)
        hits = index.as_retriever().retrieve("任意查询")
        self.assertEqual(len(hits), len(index.docstore.docs))
        self.assertTrue(all(h.score is None for h in hits))

    def test_filters_apply(self):
        index = SummaryIndex.from_documents(_V_CORPUS)
        f = MetadataFilters([MetadataFilter("cat", "采购")])
        hits = index.as_retriever().retrieve("查询", filters=f)
        self.assertEqual(len(hits), 1)


class TestKeywordTableRetriever(unittest.TestCase):

    def test_hits_inverted_index(self):
        index = KeywordTableIndex.from_documents(_K_CORPUS)
        hits = index.as_retriever(similarity_top_k=2).retrieve("线束 接插件")
        self.assertGreaterEqual(len(hits), 1)

    def test_no_keyword_returns_empty(self):
        index = KeywordTableIndex.from_documents(_K_CORPUS)
        hits = index.as_retriever().retrieve("量子引力 黑洞")
        self.assertEqual(hits, [])

    def test_retriever_keeps_docstore_node(self):
        index = KeywordTableIndex.from_documents(_K_CORPUS)
        hits = index.as_retriever().retrieve("线束")
        for h in hits:
            self.assertIn("cat", h.node.metadata)


# ───────────────────────────── 组成 7 · 路由检索器 ─────────────────────────────


class TestLLMSingleSelector(unittest.TestCase):

    def _choices(self) -> list[dict]:
        return [
            {"tool_name": "向量库", "tool_description": "语义检索"},
            {"tool_name": "关键词表", "tool_description": "关键词命中"},
        ]

    def test_select_first_choice(self):
        llm = ScriptedLLM(lambda _p: "1")
        idx, reason = LLMSingleSelector(llm).select(QueryBundle("q"), self._choices())
        self.assertEqual(idx, 0)
        self.assertTrue(reason)

    def test_select_second_choice(self):
        llm = ScriptedLLM(lambda _p: "2")
        idx, _ = LLMSingleSelector(llm).select(QueryBundle("q"), self._choices())
        self.assertEqual(idx, 1)

    def test_parse_failed_falls_back_zero(self):
        llm = ScriptedLLM(lambda _p: "不知道")
        idx, reason = LLMSingleSelector(llm).select(QueryBundle("q"), self._choices())
        self.assertEqual(idx, 0)
        self.assertEqual(reason, "parse_failed")

    def test_out_of_range_number_ignored(self):
        llm = ScriptedLLM(lambda _p: "9")
        idx, _ = LLMSingleSelector(llm).select(QueryBundle("q"), self._choices())
        self.assertEqual(idx, 0)


class TestRouterRetriever(unittest.TestCase):

    def setUp(self) -> None:
        self.vec_index = _vector_index(_V_CORPUS)
        self.kw_index = KeywordTableIndex.from_documents(_K_CORPUS)
        self.retrievers = {
            "向量库": self.vec_index.as_retriever(),
            "关键词表": self.kw_index.as_retriever(),
        }

    def _router(self, answer: str) -> RouterRetriever:
        return RouterRetriever(
            selector=LLMSingleSelector(ScriptedLLM(lambda _p: answer)),
            retriever_dict=self.retrievers,
        )

    def test_routes_to_keyword_retriever(self):
        # 候选按键名排序：["关键词表", "向量库"]，序号 1 对应关键词表
        router = self._router("1")
        hits = router.retrieve("线束 接插件")
        self.assertEqual(router.last_selection[0], "关键词表")
        self.assertGreaterEqual(len(hits), 1)

    def test_routes_to_vector_retriever(self):
        router = self._router("2")
        hits = router.retrieve("线束 铜价 单价")
        self.assertEqual(router.last_selection[0], "向量库")
        self.assertGreaterEqual(len(hits), 1)

    def test_parse_failed_uses_first(self):
        router = RouterRetriever(
            selector=LLMSingleSelector(ScriptedLLM(lambda _p: "无")),
            retriever_dict=self.retrievers,
        )
        router.retrieve("查询")
        self.assertEqual(router.last_selection[0], "关键词表")


# ───────────────────────────── 组成 7 · 融合检索器 ─────────────────────────────


class TestQueryFusionRetriever(unittest.TestCase):

    def setUp(self) -> None:
        self.r1 = _vector_index(_V_CORPUS).as_retriever(similarity_top_k=3)
        self.r2 = KeywordTableIndex.from_documents(_K_CORPUS).as_retriever()

    def test_rrf_mode_fuses(self):
        fusion = QueryFusionRetriever([self.r1, self.r2], mode="reciprocal_rerank",
                                       similarity_top_k=3, num_queries=1)
        hits = fusion.retrieve("线束 铜价")
        self.assertGreaterEqual(len(hits), 1)
        self.assertEqual(fusion.last_queries, ["线束 铜价"])
        self.assertGreaterEqual(len(fusion.last_retrieved_counts), 1)

    def test_relative_score_mode(self):
        fusion = QueryFusionRetriever([self.r1, self.r2], mode="relative_score",
                                       similarity_top_k=3)
        hits = fusion.retrieve("线束 铜价")
        self.assertGreaterEqual(len(hits), 1)

    def test_simple_mode(self):
        fusion = QueryFusionRetriever([self.r1, self.r2], mode="simple",
                                       similarity_top_k=3)
        hits = fusion.retrieve("铝合金 材料")
        self.assertGreaterEqual(len(hits), 1)

    def test_num_queries_expands_with_llm(self):
        llm = ScriptedLLM(lambda _p: "替代问题一\n替代问题二")
        fusion = QueryFusionRetriever([self.r1], num_queries=3, llm=llm)
        fusion.retrieve("原始问题")
        self.assertEqual(len(fusion.last_queries), 3)

    def test_num_queries_one_no_expansion(self):
        fusion = QueryFusionRetriever([self.r1], num_queries=1)
        fusion.retrieve("原始问题")
        self.assertEqual(fusion.last_queries, ["原始问题"])


# ───────────────────────────── 组成 7 · 自动合并 ─────────────────────────────


def _hierarchical_setup():
    parent = TextNode(text="父节点综合正文：线束与材料成本汇总。", node_id="parent-p")
    children = [
        TextNode(text="子节点一：线束铜价。", node_id="c1"),
        TextNode(text="子节点二：线束走向。", node_id="c2"),
        TextNode(text="子节点三：材料替代。", node_id="c3"),
    ]
    for child in children:
        child.relationships[NodeRelationship.PARENT] = RelatedNodeInfo(node_id=parent.node_id)
    parent.relationships[NodeRelationship.CHILD] = [
        RelatedNodeInfo(node_id=c.node_id) for c in children
    ]
    ctx = StorageContext()
    ctx.docstore.add_documents([parent] + children)
    return parent, children, ctx


class _StubRetriever(BaseRetriever):
    """确定性桩：固定返回给定节点，替代真实向量检索器以隔离合并逻辑。"""

    def __init__(self, nodes: list[NodeWithScore]) -> None:
        super().__init__()
        self._nodes = nodes

    def _retrieve(self, query_bundle, filters=None):
        return list(self._nodes)


class TestAutoMergingRetriever(unittest.TestCase):

    def test_merge_when_ratio_above_threshold(self):
        parent, children, ctx = _hierarchical_setup()
        stub = _StubRetriever([
            NodeWithScore(node=children[0], score=0.9),
            NodeWithScore(node=children[1], score=0.8),
        ])
        retriever = AutoMergingRetriever(stub, ctx, simple_ratio_thresh=0.5)
        hits = retriever.retrieve("线束 成本")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].node.node_id, parent.node_id)
        self.assertEqual(retriever.last_merges, [(parent.node_id, 2, 3)])

    def test_no_merge_when_ratio_below_threshold(self):
        parent, children, ctx = _hierarchical_setup()
        stub = _StubRetriever([NodeWithScore(node=children[0], score=0.9)])
        retriever = AutoMergingRetriever(stub, ctx, simple_ratio_thresh=0.5)
        hits = retriever.retrieve("线束 成本")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].node.node_id, children[0].node_id)
        self.assertEqual(retriever.last_merges, [])

    def test_parent_missing_falls_back_to_children(self):
        parent, children, ctx = _hierarchical_setup()
        ctx.docstore.delete_node(parent.node_id)
        stub = _StubRetriever([
            NodeWithScore(node=children[0], score=0.9),
            NodeWithScore(node=children[1], score=0.8),
        ])
        retriever = AutoMergingRetriever(stub, ctx, simple_ratio_thresh=0.5)
        hits = retriever.retrieve("查询")
        self.assertEqual(len(hits), 2)


# ───────────────────────────── 组成 7 · 递归检索器 ─────────────────────────────


class TestRecursiveRetriever(unittest.TestCase):

    def test_recurses_into_ref_retriever(self):
        n0 = TextNode(text="父节点正文", node_id="n0", metadata={"ref": "r1"})
        n1 = TextNode(text="子节点正文", node_id="n1")
        r0 = _StubRetriever([NodeWithScore(node=n0, score=1.0)])
        r1 = _StubRetriever([NodeWithScore(node=n1, score=0.9)])
        rec = RecursiveRetriever(root_id="r0", retriever_dict={"r0": r0, "r1": r1})
        hits = rec.retrieve("查询")
        # 子结果排在父结果前
        self.assertEqual([h.node.node_id for h in hits], ["n1", "n0"])

    def test_no_ref_stops_recursion(self):
        n0 = TextNode(text="无 ref 节点", node_id="n0")
        r0 = _StubRetriever([NodeWithScore(node=n0, score=1.0)])
        rec = RecursiveRetriever(root_id="r0", retriever_dict={"r0": r0})
        hits = rec.retrieve("查询")
        self.assertEqual([h.node.node_id for h in hits], ["n0"])

    def test_max_depth_respected(self):
        n0 = TextNode(text="链路", node_id="n0", metadata={"ref": "r1"})
        n1 = TextNode(text="链路", node_id="n1", metadata={"ref": "r0"})
        r0 = _StubRetriever([NodeWithScore(node=n0, score=1.0)])
        r1 = _StubRetriever([NodeWithScore(node=n1, score=0.9)])
        rec = RecursiveRetriever(root_id="r0", retriever_dict={"r0": r0, "r1": r1},
                                max_depth=1)
        hits = rec.retrieve("查询")
        # max_depth=1 时不再二次下钻
        self.assertIn("n0", [h.node.node_id for h in hits])


# ───────────────────────────── 组成 8 · 后处理器 ─────────────────────────────


def _nws(text: str, score: float | None, metadata: dict | None = None) -> NodeWithScore:
    return NodeWithScore(node=TextNode(text=text, metadata=metadata or {}), score=score)


class TestSimilarityPostprocessor(unittest.TestCase):

    def test_keeps_above_cutoff(self):
        nodes = [_nws("a", 0.9), _nws("b", 0.2), _nws("c", None)]
        out = SimilarityPostprocessor(similarity_cutoff=0.5).postprocess_nodes(nodes)
        self.assertEqual([n.node.text for n in out], ["a"])

    def test_none_score_treated_zero(self):
        nodes = [_nws("无分", None)]
        out = SimilarityPostprocessor(similarity_cutoff=0.0).postprocess_nodes(nodes)
        self.assertEqual(len(out), 1)

    def test_cutoff_zero_keeps_all_positive(self):
        nodes = [_nws("a", 0.1), _nws("b", -0.2)]
        out = SimilarityPostprocessor(0.0).postprocess_nodes(nodes)
        self.assertEqual([n.node.text for n in out], ["a"])


class TestKeywordNodePostprocessor(unittest.TestCase):

    def test_required_keywords(self):
        nodes = [_nws("线束铜价上涨", 0.9), _nws("铝合金轻量化", 0.8)]
        out = KeywordNodePostprocessor(required_keywords=["线束"]).postprocess_nodes(nodes)
        self.assertEqual([n.node.text for n in out], ["线束铜价上涨"])

    def test_exclude_keywords(self):
        nodes = [_nws("线束铜价", 0.9), _nws("线束物流", 0.8)]
        out = KeywordNodePostprocessor(exclude_keywords=["物流"]).postprocess_nodes(nodes)
        self.assertEqual([n.node.text for n in out], ["线束铜价"])

    def test_case_insensitive_match(self):
        nodes = [_nws("Battery 成本", 0.9)]
        out = KeywordNodePostprocessor(required_keywords=["battery"]).postprocess_nodes(nodes)
        self.assertEqual(len(out), 1)


class TestMetadataReplacementPostProcessor(unittest.TestCase):

    def test_replaces_text_keeps_id_score(self):
        nodes = [_nws("原始正文", 0.9, {"window": "窗口内的相邻正文"})]
        out = MetadataReplacementPostProcessor("window").postprocess_nodes(nodes)
        self.assertEqual(out[0].node.text, "窗口内的相邻正文")
        self.assertEqual(out[0].score, 0.9)
        self.assertIn("window", out[0].node.metadata)

    def test_missing_key_keeps_node(self):
        nodes = [_nws("无窗口元数据", 0.8)]
        out = MetadataReplacementPostProcessor("window").postprocess_nodes(nodes)
        self.assertEqual(out[0].node.text, "无窗口元数据")


class TestLLMRerank(unittest.TestCase):

    def test_picks_order_from_response(self):
        nodes = [_nws("候选一", 0.3), _nws("候选二", 0.5), _nws("候选三", 0.4)]
        rerank = LLMRerank(ScriptedLLM(lambda _p: "2, 1"), top_n=2)
        out = rerank.postprocess_nodes(nodes, query_str="查询")
        self.assertEqual([n.node.text for n in out], ["候选二", "候选一"])
        self.assertIn("1.", rerank.last_prompt)

    def test_empty_nodes_returns_empty(self):
        rerank = LLMRerank(ScriptedLLM(lambda _p: "1"))
        self.assertEqual(rerank.postprocess_nodes([]), [])

    def test_invalid_numbers_fallback_to_first_n(self):
        nodes = [_nws("候选一", 0.3), _nws("候选二", 0.5)]
        rerank = LLMRerank(ScriptedLLM(lambda _p: "无序号"), top_n=2)
        out = rerank.postprocess_nodes(nodes)
        self.assertEqual(len(out), 2)

    def test_out_of_range_index_dropped(self):
        nodes = [_nws("候选一", 0.3), _nws("候选二", 0.5)]
        rerank = LLMRerank(ScriptedLLM(lambda _p: "5"), top_n=2)
        out = rerank.postprocess_nodes(nodes)
        self.assertEqual(len(out), 2)


class TestApplyPostprocessorsOrder(unittest.TestCase):

    def test_chain_executes_in_order(self):
        nodes = [
            _nws("线束铜价", 0.9, {"cat": "线束"}),
            _nws("物流成本", 0.8, {"cat": "物流"}),
            _nws("材料报价", 0.1, {"cat": "材料"}),
        ]
        chain = [
            SimilarityPostprocessor(0.5),
            KeywordNodePostprocessor(exclude_keywords=["物流"]),
        ]
        out = apply_postprocessors(nodes, chain, query_str="查询")
        self.assertEqual([n.node.text for n in out], ["线束铜价"])

    def test_empty_chain_returns_input(self):
        nodes = [_nws("a", 0.9)]
        self.assertIs(apply_postprocessors(nodes, None), nodes)


if __name__ == "__main__":
    unittest.main()
