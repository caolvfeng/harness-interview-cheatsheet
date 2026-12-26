# -*- coding: utf-8 -*-
"""index.py 混合索引：BM25 词法 + 向量、RRF 融合、父子归并、统计。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import HashEmbedding, HybridIndex, IndexRecord  # noqa: E402
from mini_weknora import index  # noqa: E402
from mini_weknora.errors import ValidationError  # noqa: E402


def _rec(rid: str, text: str, tenant: str = "t1", kb: str = "kb-1",
         parent: str = "", metadata=None) -> IndexRecord:
    return IndexRecord(
        id=rid, kb_id=kb, tenant_id=tenant,
        vector=HashEmbedding().embed(text), text=text,
        parent_id=parent, metadata=dict(metadata or {}),
    )


class TestConstants(unittest.TestCase):
    def test_bm25_params(self) -> None:
        self.assertEqual(index.BM25_K1, 1.2)
        self.assertEqual(index.BM25_B, 0.75)


class TestIndexRecord(unittest.TestCase):
    def test_defaults(self) -> None:
        r = IndexRecord(id="c1", kb_id="k", tenant_id="t")
        self.assertEqual(r.vector, [])
        self.assertEqual(r.text, "")
        self.assertEqual(r.metadata, {})
        self.assertEqual(r.parent_id, "")


class TestAddDeleteStats(unittest.TestCase):
    def setUp(self) -> None:
        self.idx = HybridIndex()
        self.idx.add([_rec("c1", "苹果价格", kb="kb-1"), _rec("c2", "天气晴朗", kb="kb-2")])

    def test_stats(self) -> None:
        stats = self.idx.stats()
        self.assertEqual(stats["records"], 2)
        self.assertEqual(stats["by_kb"], {"kb-1": 1, "kb-2": 1})
        self.assertGreater(stats["terms"], 0)

    def test_duplicate_id_overwrites(self) -> None:
        self.idx.add([_rec("c1", "全新文本")])
        self.assertEqual(self.idx.stats()["records"], 2)
        self.assertEqual(self.idx.records["c1"].text, "全新文本")

    def test_delete(self) -> None:
        self.idx.delete(["c1"])
        self.assertEqual(self.idx.stats()["records"], 1)
        self.assertNotIn("c1", self.idx.records)

    def test_empty_stats(self) -> None:
        empty = HybridIndex()
        self.assertEqual(empty.stats(), {"records": 0, "terms": 0, "by_kb": {}})

    def test_empty_record_id_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.idx.add([IndexRecord(id="", kb_id="k", tenant_id="t")])
        self.assertIn("index record id is empty", str(ctx.exception))


class TestKeywordSearch(unittest.TestCase):
    def setUp(self) -> None:
        self.idx = HybridIndex()
        self.idx.add([
            _rec("c1", "比亚迪海豹价格多少", tenant="t1", kb="kb-1"),
            _rec("c2", "海豹续航里程", tenant="t1", kb="kb-1"),
            _rec("c3", " unrelated 内容", tenant="t2", kb="kb-9"),
        ])

    def test_hit_returned(self) -> None:
        hits = self.idx.search_keyword("海豹价格")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["tenant_id"], "t1")

    def test_tenant_filter(self) -> None:
        hits = self.idx.search_keyword("unrelated", filters={"tenant_id": "t1"})
        self.assertEqual(hits, [])

    def test_kb_ids_filter(self) -> None:
        self.idx.add([_rec("c4", "海豹的配置", tenant="t1", kb="kb-2")])
        hits = self.idx.search_keyword("海豹", filters={"kb_ids": ["kb-2"]})
        self.assertEqual([h["id"] for h in hits], ["c4"])

    def test_no_terms_returns_empty(self) -> None:
        self.assertEqual(self.idx.search_keyword(""), [])

    def test_empty_index(self) -> None:
        self.assertEqual(HybridIndex().search_keyword("x"), [])


class TestVectorSearch(unittest.TestCase):
    def setUp(self) -> None:
        self.idx = HybridIndex()
        self.idx.add([_rec("c1", "苹果价格", tenant="t1"), _rec("c2", "完全不同的话题", tenant="t2")])

    def test_hit_returned(self) -> None:
        vec = HashEmbedding().embed("苹果")
        hits = self.idx.search_vector(vec)
        self.assertTrue(hits)

    def test_filter(self) -> None:
        vec = HashEmbedding().embed("话题")
        hits = self.idx.search_vector(vec, filters={"tenant_id": "t1"})
        self.assertEqual([h["tenant_id"] for h in hits], ["t1"])

    def test_empty_index(self) -> None:
        self.assertEqual(HybridIndex().search_vector([0.0] * 64), [])


class TestHybridAndRrf(unittest.TestCase):
    def test_hybrid_returns_hits(self) -> None:
        idx = HybridIndex()
        idx.add([_rec("c1", "海豹价格")])
        hits = idx.search_hybrid("海豹价格", HashEmbedding().embed("海豹价格"))
        self.assertTrue(hits)

    def test_rrf_exact_score(self) -> None:
        r1 = [{"id": "a"}, {"id": "b"}]
        r2 = [{"id": "b"}, {"id": "c"}]
        fused = HybridIndex.rrf_fuse([r1, r2], k=60)
        score_b = next(h["score"] for h in fused if h["id"] == "b")
        self.assertAlmostEqual(score_b, 1 / 61 + 1 / 62, places=6)

    def test_rrf_order_and_single_source(self) -> None:
        fused = HybridIndex.rrf_fuse([[{"id": "x"}], [{"id": "x"}]], k=60)
        self.assertEqual(len(fused), 1)
        self.assertAlmostEqual(fused[0]["score"], 2 / 61, places=6)

    def test_rrf_single_ranking(self) -> None:
        fused = HybridIndex.rrf_fuse([[{"id": "a"}, {"id": "b"}]], k=60)
        self.assertEqual([h["id"] for h in fused], ["a", "b"])
        self.assertAlmostEqual(fused[0]["score"], 1 / 61, places=6)


class TestParentAwareTopK(unittest.TestCase):
    def test_same_parent_one_slot(self) -> None:
        hits = [
            {"id": "c1", "parent_id": "p1"}, {"id": "c2", "parent_id": "p1"},
            {"id": "c3", "parent_id": ""}, {"id": "c4", "parent_id": "p2"},
        ]
        picked = HybridIndex.parent_aware_top_k(hits, {"p1": [], "p2": []}, top_k=2)
        self.assertEqual([h["id"] for h in picked], ["c1", "c3"])

    def test_no_parent_independent(self) -> None:
        hits = [{"id": "c1", "parent_id": ""}, {"id": "c2", "parent_id": ""}]
        picked = HybridIndex.parent_aware_top_k(hits, {}, top_k=5)
        self.assertEqual(len(picked), 2)

    def test_top_k_truncation(self) -> None:
        hits = [{"id": f"c{i}", "parent_id": ""} for i in range(4)]
        picked = HybridIndex.parent_aware_top_k(hits, {}, top_k=2)
        self.assertEqual(len(picked), 2)


if __name__ == "__main__":
    unittest.main()
