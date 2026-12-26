# -*- coding: utf-8 -*-
"""retrieval.py：RRF / 加权融合 / 启发式重排 / hybrid_search 结果与 stats。"""
import unittest

from mini_ragflow import (
    MemoryDocEngine,
    RetrievalResult,
    hybrid_search,
    rerank,
    rrf_fuse,
    weighted_fuse,
)
from mini_ragflow.entities import Chunk


def _make_chunk(cid: str, content: str, tokens: int = 10) -> Chunk:
    return Chunk(
        id=cid, doc_id="doc-0001", kb_id="kb-0001", content=content,
        doc_name="d1.pdf", page_num=1, tokens=tokens,
        metadata={"doc_id": "doc-0001", "page_num": 1, "tokens": tokens},
    )


def _engine_with(chunks: list[Chunk]) -> MemoryDocEngine:
    eng = MemoryDocEngine()
    eng.index_chunks(chunks)
    return eng


class TestRrfFuse(unittest.TestCase):
    def test_hand_computed_scores(self):
        rankings = {"v": ["c1", "c2"], "k": ["c2", "c3"]}
        result = rrf_fuse(rankings, k=60)
        scores = dict(result)
        self.assertAlmostEqual(scores["c1"], round(1 / 61, 4), places=4)
        self.assertAlmostEqual(
            scores["c2"], round(1 / 62 + 1 / 61, 4), places=4
        )
        self.assertAlmostEqual(scores["c3"], round(1 / 62, 4), places=4)

    def test_order_by_desc_score(self):
        rankings = {"v": ["c1", "c2"], "k": ["c2", "c3"]}
        result = rrf_fuse(rankings, k=60)
        self.assertEqual([cid for cid, _ in result], ["c2", "c1", "c3"])

    def test_single_ranking(self):
        result = rrf_fuse({"v": ["a", "b"]}, k=60)
        self.assertEqual(result[0], ("a", round(1 / 61, 4)))
        self.assertEqual(result[1], ("b", round(1 / 62, 4)))


class TestWeightedFuse(unittest.TestCase):
    def test_minmax_normalization(self):
        vector = [("c1", 0.9), ("c2", 0.2)]
        keyword = [("c1", 0.1), ("c3", 0.8)]
        result = dict(weighted_fuse(vector, keyword, 0.3, 0.7))
        # 缺项侧按 0 并入同一路 min-max：向量 c1=1.0/c2=0.2222/c3=0；
        # 全文 c3=1.0/c1=0.125/c2=0
        self.assertAlmostEqual(result["c3"], round(0.7 * 1.0, 4), places=4)
        self.assertAlmostEqual(
            result["c1"], round(0.3 * 1.0 + 0.7 * 0.125, 4), places=4
        )
        self.assertAlmostEqual(
            result["c2"], round(0.3 * (0.2 / 0.9), 4), places=4
        )

    def test_missing_side_recorded_zero(self):
        vector = [("c1", 0.5)]
        keyword = [("c2", 0.5)]
        result = dict(weighted_fuse(vector, keyword))
        # 单边唯一值归一为 1.0，缺项侧记 0
        self.assertAlmostEqual(result["c1"], round(0.3 * 1.0, 4), places=4)
        self.assertAlmostEqual(result["c2"], round(0.7 * 1.0, 4), places=4)

    def test_order_desc_score(self):
        vector = [("c1", 0.9), ("c2", 0.2)]
        keyword = [("c1", 0.1), ("c3", 0.8)]
        result = weighted_fuse(vector, keyword, 0.3, 0.7)
        self.assertEqual([cid for cid, _ in result], ["c3", "c1", "c2"])


class TestRerank(unittest.TestCase):
    def test_coverage_and_bonus_score(self):
        chunks = [_make_chunk("chunk-0001", "线束 报价 压接 端子")]
        result = rerank("线束 报价", chunks, scores=[0.5])
        score = result[0][1]
        # coverage=1.0, bonus=0.1, base*0.2=0.1
        self.assertAlmostEqual(score, round(0.5 * 0.2 + 1.0 + 0.1, 4), places=4)

    def test_non_matching_chunk_low_score(self):
        chunks = [_make_chunk("chunk-0002", "物流 包装 良率 供应商")]
        result = rerank("线束 报价", chunks, scores=[0.5])
        # coverage=0, bonus=0, base*0.2=0.1
        self.assertAlmostEqual(result[0][1], round(0.5 * 0.2, 4), places=4)

    def test_base_score_multiplied_by_02(self):
        chunks = [_make_chunk("chunk-0003", "无关内容")]
        result = rerank("线束", chunks, scores=[1.0])
        self.assertAlmostEqual(result[0][1], round(1.0 * 0.2, 4), places=4)

    def test_rerank_returns_chunk_score_pairs(self):
        chunks = [
            _make_chunk("chunk-0001", "线束 报价"),
            _make_chunk("chunk-0002", "物流 包装"),
        ]
        result = rerank("线束 报价", chunks)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0][0].id, "chunk-0001")


class TestHybridSearch(unittest.TestCase):
    def setUp(self):
        self.chunks = [
            _make_chunk("chunk-0001", "线束 报价 压接 端子"),
            _make_chunk("chunk-0002", "物流 包装 良率 供应商"),
            _make_chunk("chunk-0003", "铜价 上涨 带动 成本"),
            _make_chunk("chunk-0004", "碳酸锂 域控制器 报价"),
        ]
        self.eng = _engine_with(self.chunks)

    def test_returns_retrieval_result(self):
        result = hybrid_search(self.eng, "线束 报价", ["kb-0001"])
        self.assertIsInstance(result, RetrievalResult)

    def test_stats_exact_five_keys(self):
        result = hybrid_search(self.eng, "线束 报价", ["kb-0001"])
        self.assertEqual(
            set(result.stats.keys()),
            {"vector_hits", "keyword_hits", "fused", "kept", "rerank"},
        )

    def test_top_k_truncation(self):
        result = hybrid_search(self.eng, "线束 报价", ["kb-0001"], top_k=2)
        self.assertLessEqual(len(result.chunks), 2)
        self.assertEqual(len(result.scores), len(result.chunks))

    def test_similarity_threshold_filters(self):
        loose = hybrid_search(self.eng, "线束 报价", ["kb-0001"],
                              similarity_threshold=0.0)
        strict = hybrid_search(self.eng, "线束 报价", ["kb-0001"],
                               similarity_threshold=0.9)
        self.assertLessEqual(len(strict.chunks), len(loose.chunks))
        self.assertEqual(strict.stats["kept"], len(strict.chunks))

    def test_rerank_flag_on(self):
        result = hybrid_search(self.eng, "线束 报价", ["kb-0001"], rerank=True)
        self.assertEqual(result.stats["rerank"], 1)
        self.assertEqual(len(result.chunks), len(result.scores))

    def test_rerank_flag_off(self):
        result = hybrid_search(self.eng, "线束 报价", ["kb-0001"], rerank=False)
        self.assertEqual(result.stats["rerank"], 0)

    def test_vector_and_keyword_hit_counts(self):
        result = hybrid_search(self.eng, "线束 报价", ["kb-0001"])
        self.assertGreaterEqual(result.stats["vector_hits"], 1)
        self.assertGreaterEqual(result.stats["keyword_hits"], 1)

    def test_chunks_scores_parallel(self):
        result = hybrid_search(self.eng, "铜价 成本", ["kb-0001"], top_k=3)
        self.assertEqual(len(result.chunks), len(result.scores))
        self.assertIsInstance(result.chunks[0], Chunk)


if __name__ == "__main__":
    unittest.main()
