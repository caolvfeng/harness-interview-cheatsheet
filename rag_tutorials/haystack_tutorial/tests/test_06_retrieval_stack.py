# -*- coding: utf-8 -*-
"""tests/test_06_retrieval_stack.py

覆盖组成 5「检索、融合与重排」：
  - MockTextEmbedder / MockDocumentEmbedder：确定性嵌入（同文同向量）、dimension、prefix/suffix 影响
  - InMemoryBM25Retriever：top_k、scale_score、filters + filter_policy（REPLACE 默认 / MERGE 组合）
  - InMemoryEmbeddingRetriever：dot_product / cosine 相似度、scale_score、embedding 回传置空、过滤
  - DocumentJoiner：CONCATENATE / MERGE / RECIPROCAL_RANK_FUSION（k=61 精确算分）/ top_k
  - LostInTheMiddleRanker：top_k、word_count_threshold

对应真实源码：haystack/components/{embedders,retrievers,joiners,rankers}/、haystack/utils/misc.py(RRF)
对应 mini 模块：mini_haystack.embedders / retrievers / joiners / rankers

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    Document, DocumentJoiner, FilterPolicy, InMemoryBM25Retriever, InMemoryDocumentStore, InMemoryEmbeddingRetriever,
    JoinMode, LostInTheMiddleRanker, MockDocumentEmbedder, MockTextEmbedder,
)

DOCS = [
    Document(content="铜价上涨推高线束报价，需看联动条款。", id="d1", meta={"cat": "线束", "dept": "采购", "year": 2026}),
    Document(content="铝件调价按季度均价结算。", id="d2", meta={"cat": "材料", "dept": "材料", "year": 2025}),
    Document(content="BOM 成本测算含材料费与工序费。", id="d3", meta={"cat": "成本", "dept": "成本", "year": 2026}),
    Document(content="包装物流费按体积分档。", id="d4", meta={"cat": "物流", "dept": "采购", "year": 2025}),
]


class TestEmbedders(unittest.TestCase):
    def test_text_embedder_deterministic(self):
        e = MockTextEmbedder(dimension=8)
        a = e.run(text="铜价 线束")["embedding"]
        b = MockTextEmbedder(dimension=8).run(text="铜价 线束")["embedding"]
        self.assertEqual(len(a), 8)
        self.assertEqual(a, b)
        self.assertNotEqual(a, e.run(text="铝件")["embedding"])

    def test_text_embedder_prefix_changes_vector(self):
        a = MockTextEmbedder(dimension=8).run(text="铜价")["embedding"]
        b = MockTextEmbedder(dimension=8, prefix="query: ").run(text="铜价")["embedding"]
        self.assertNotEqual(a, b)

    def test_text_embedder_bad_dimension(self):
        with self.assertRaises((ValueError, TypeError)):
            MockTextEmbedder(dimension=0).run(text="x")

    def test_document_embedder_sets_embedding_on_copy(self):
        res = MockDocumentEmbedder(dimension=6).run(documents=[Document(content="铜价", id="x")])
        d = res["documents"][0]
        self.assertEqual(len(d.embedding), 6)
        self.assertIn("meta", res)
        self.assertIsNone(DOCS[0].embedding)


class TestBM25(unittest.TestCase):
    def setUp(self):
        self.store = InMemoryDocumentStore()
        self.store.write_documents(DOCS)

    def test_rank_and_top_k(self):
        r = InMemoryBM25Retriever(self.store, top_k=2)
        ds = r.run(query="铜价 线束")["documents"]
        self.assertEqual([d.id for d in ds], ["d1", "d2"])
        self.assertTrue(ds[0].score > ds[1].score)

    def test_scale_score_in_unit_interval(self):
        ds = InMemoryBM25Retriever(self.store, top_k=4).run(query="铜价 线束", scale_score=True)["documents"]
        self.assertTrue(all(0.0 <= d.score <= 1.0 for d in ds))
        self.assertEqual(ds[0].id, "d1")

    def test_filters_and_scale_override(self):
        r = InMemoryBM25Retriever(self.store, top_k=4, filters={"field": "meta.dept", "operator": "==", "value": "采购"})
        self.assertEqual({d.id for d in r.run(query="铜价 线束 包装")["documents"]}, {"d1", "d4"})

    def test_filter_policy_merge_protects_acl(self):
        acl = {"field": "meta.dept", "operator": "==", "value": "采购"}
        rt = {"field": "meta.year", "operator": "==", "value": 2026}
        replaced = InMemoryBM25Retriever(self.store, top_k=4, filters=acl).run(query="铜价 成本 测算", filters=rt)["documents"]
        self.assertEqual({d.id for d in replaced}, {"d1", "d3"})  # 越权：ACL 被顶掉，非采购的 d3 也返回
        merged = InMemoryBM25Retriever(self.store, top_k=4, filters=acl, filter_policy=FilterPolicy.MERGE).run(query="铜价 成本 测算", filters=rt)["documents"]
        self.assertEqual([d.id for d in merged], ["d1"])

    def test_bm25_algorithm_attribute(self):
        for algo in ("BM25L", "BM25Okapi"):
            s = InMemoryDocumentStore(bm25_algorithm=algo)
            s.write_documents(DOCS)
            self.assertTrue(InMemoryBM25Retriever(s, top_k=1).run(query="铜价 线束")["documents"])

    def test_empty_store_returns_empty(self):
        self.assertEqual(InMemoryBM25Retriever(InMemoryDocumentStore(), top_k=3).run(query="铜价")["documents"], [])


class TestEmbeddingRetriever(unittest.TestCase):
    def test_similarity_ranking(self):
        for fn in ("dot_product", "cosine"):
            store = InMemoryDocumentStore(embedding_similarity_function=fn)
            store.write_documents(MockDocumentEmbedder(dimension=8).run(documents=DOCS)["documents"])
            q = MockTextEmbedder(dimension=8).run(text="铜价 线束")["embedding"]
            ds = InMemoryEmbeddingRetriever(store, top_k=4).run(query_embedding=q)["documents"]
            self.assertEqual(len(ds), 4)
            scores = [d.score for d in ds]
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertTrue(all(d.embedding is None for d in ds))

    def test_scale_score(self):
        store = InMemoryDocumentStore()
        store.write_documents(MockDocumentEmbedder(dimension=8).run(documents=DOCS)["documents"])
        q = MockTextEmbedder(dimension=8).run(text="铜价 线束")["embedding"]
        ds = InMemoryEmbeddingRetriever(store, top_k=4).run(query_embedding=q, scale_score=True)["documents"]
        self.assertTrue(all(0.0 <= d.score <= 1.0 for d in ds))

    def test_store_without_embeddings(self):
        store = InMemoryDocumentStore()
        store.write_documents(DOCS)
        q = MockTextEmbedder(dimension=8).run(text="铜价")["embedding"]
        self.assertEqual(InMemoryEmbeddingRetriever(store, top_k=2).run(query_embedding=q)["documents"], [])


class TestJoiners(unittest.TestCase):
    LISTS = [
        [Document(content="a", id="1", score=0.9), Document(content="b", id="2", score=0.4)],
        [Document(content="b", id="2", score=0.8), Document(content="c", id="3", score=0.3)],
    ]

    def test_concatenate_dedup_keeps_first_order(self):
        ds = DocumentJoiner(join_mode=JoinMode.CONCATENATE).run(documents=[list(x) for x in self.LISTS])["documents"]
        self.assertEqual([d.id for d in ds], ["1", "2", "3"])
        self.assertEqual(ds[1].score, 0.8)  # 重复 id 保留更高分

    def test_merge_weighted_scores(self):
        ds = DocumentJoiner(join_mode=JoinMode.MERGE, weights=[0.3, 0.7]).run(documents=[list(x) for x in self.LISTS])["documents"]
        scores = {d.id: round(d.score, 6) for d in ds}
        self.assertAlmostEqual(scores["1"], 0.27)
        self.assertAlmostEqual(scores["2"], 0.4 * 0.3 + 0.8 * 0.7)
        self.assertAlmostEqual(scores["3"], 0.21)

    def test_rrf_exact_formula(self):
        ds = DocumentJoiner(join_mode=JoinMode.RECIPROCAL_RANK_FUSION, top_k=3).run(documents=[list(x) for x in self.LISTS])["documents"]
        self.assertEqual(ds[0].id, "2")  # 两路都命中
        scores = {d.id: d.score for d in ds}
        # k=61；默认 weights 被归一化为 [0.5, 0.5]；scores[doc] = sum(w * n / (61 + rank)) / (n / 61)，n=2
        self.assertAlmostEqual(scores["2"], (0.5 * 2 / 62 + 0.5 * 2 / 61) / (2 / 61), places=9)
        self.assertAlmostEqual(scores["1"], (0.5 * 2 / 61) / (2 / 61), places=9)
        self.assertAlmostEqual(scores["3"], (0.5 * 2 / 62) / (2 / 61), places=9)

    def test_join_mode_string_and_invalid(self):
        ds = DocumentJoiner(join_mode="merge").run(documents=[list(x) for x in self.LISTS])["documents"]
        self.assertEqual(len(ds), 3)
        with self.assertRaises(ValueError):
            DocumentJoiner(join_mode="nope")

    def test_top_k(self):
        ds = DocumentJoiner(join_mode=JoinMode.CONCATENATE, top_k=2).run(documents=[list(x) for x in self.LISTS])["documents"]
        self.assertEqual(len(ds), 2)


class TestRanker(unittest.TestCase):
    DOCS = [Document(content=f"doc{i} " * (i + 1), id=str(i + 1), score=round(1 - i * 0.1, 6)) for i in range(6)]

    def test_top_k(self):
        ds = LostInTheMiddleRanker(top_k=5).run(documents=list(self.DOCS))["documents"]
        self.assertEqual(len(ds), 5)

    def test_lowest_score_in_middle(self):
        ds = LostInTheMiddleRanker().run(documents=list(self.DOCS))["documents"]
        ids = [d.id for d in ds]
        self.assertEqual(len(ids), 6)
        self.assertEqual(ids[len(ids) // 2], "6")  # 分数最低的放中间
        self.assertEqual(ids[0], "1")  # 最高分放开头

    def test_word_count_threshold(self):
        ds = LostInTheMiddleRanker(word_count_threshold=10).run(documents=list(self.DOCS))["documents"]
        self.assertTrue(1 <= len(ds) <= 6)

    def test_empty(self):
        self.assertEqual(LostInTheMiddleRanker().run(documents=[])["documents"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)