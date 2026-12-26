# -*- coding: utf-8 -*-
"""embedding.py 分词 / 哈希向量 / cosine / BM25-lite；docengine.py 内存引擎与过滤。"""
import math
import unittest

from mini_ragflow import (
    DEFAULT_DIM,
    MemoryDocEngine,
    RetrievalError,
    bm25_scores,
    cosine,
    estimate_tokens,
    hash_embed,
    tokenize,
)
from mini_ragflow.entities import Chunk


def _make_chunk(cid: str, content: str, doc_id: str = "doc-0001",
                kb_id: str = "kb-0001", page_num: int = 1, tokens: int = 10) -> Chunk:
    return Chunk(
        id=cid, doc_id=doc_id, kb_id=kb_id, content=content,
        doc_name="d1.pdf", page_num=page_num, tokens=tokens,
        metadata={"doc_id": doc_id, "page_num": page_num, "tokens": tokens},
    )


class TestTokenize(unittest.TestCase):
    def test_ascii_words_lowercased(self):
        self.assertEqual(tokenize("Hello World ABC"), ["hello", "world", "abc"])

    def test_chinese_bigrams(self):
        self.assertEqual(tokenize("线束"), ["线束"])
        self.assertEqual(tokenize("铜价"), ["铜价"])

    def test_single_chinese_char_kept(self):
        self.assertEqual(tokenize("价"), ["价"])

    def test_mixed_text_order(self):
        toks = tokenize("Hello 线束 Copper")
        self.assertEqual(toks, ["hello", "线束", "copper"])

    def test_empty_text(self):
        self.assertEqual(tokenize(""), [])


class TestHashEmbed(unittest.TestCase):
    def test_dimension_default(self):
        self.assertEqual(len(hash_embed("线束报价")), DEFAULT_DIM)
        self.assertEqual(DEFAULT_DIM, 64)

    def test_l2_norm_approx_one(self):
        vec = hash_embed("线束报价随铜价波动")
        norm = math.sqrt(sum(v * v for v in vec))
        self.assertLess(abs(norm - 1.0), 0.02)

    def test_deterministic_same_text_same_vector(self):
        self.assertEqual(hash_embed("线束报价"), hash_embed("线束报价"))

    def test_cosine_self_is_one(self):
        vec = hash_embed("线束报价")
        self.assertAlmostEqual(cosine(vec, vec), 1.0, places=3)

    def test_different_texts_vectors_differ(self):
        a = hash_embed("线束报价")
        b = hash_embed("物流包装良率")
        self.assertNotEqual(a, b)

    def test_custom_dimension(self):
        self.assertEqual(len(hash_embed("线束", dim=32)), 32)


class TestEstimateTokens(unittest.TestCase):
    def test_values(self):
        self.assertEqual(estimate_tokens("线束"), 2)      # ceil(2*0.7)=2
        self.assertEqual(estimate_tokens("abcdefghij"), 7)  # ceil(10*0.7)=7
        self.assertEqual(estimate_tokens("123"), 3)         # ceil(3*0.7)=3

    def test_empty_at_least_one(self):
        self.assertEqual(estimate_tokens(""), 1)


class TestCosine(unittest.TestCase):
    def test_identical_vectors(self):
        vec = hash_embed("端子压接")
        self.assertAlmostEqual(cosine(vec, vec), 1.0, places=3)

    def test_range_between_zero_and_one(self):
        a = hash_embed("线束报价")
        b = hash_embed("铜价成本")
        self.assertGreaterEqual(cosine(a, b), 0.0)
        self.assertLessEqual(cosine(a, b), 1.0)


class TestBm25(unittest.TestCase):
    def test_length_matches_docs(self):
        docs = ["线束 报价 端子", "物流 包装 良率"]
        scores = bm25_scores("线束 报价", docs)
        self.assertEqual(len(scores), len(docs))

    def test_relevant_doc_scores_higher(self):
        docs = ["线束 报价 压接 端子", "物流 包装 良率 供应商"]
        scores = bm25_scores("线束 报价", docs)
        self.assertGreater(scores[0], scores[1])

    def test_no_hit_doc_score_zero(self):
        docs = ["线束 报价", "物流 包装"]
        scores = bm25_scores("碳酸锂 域控制器", docs)
        self.assertEqual(scores[1], 0.0)


class TestMemoryDocEngineIndex(unittest.TestCase):
    def setUp(self):
        self.eng = MemoryDocEngine()
        self.chunks = [
            _make_chunk("chunk-0001", "线束 报价 压接 端子", page_num=1, tokens=10),
            _make_chunk("chunk-0002", "物流 包装 良率 供应商", page_num=2, tokens=8),
        ]
        self.eng.index_chunks(self.chunks)

    def test_count_and_stats(self):
        self.assertEqual(self.eng.count(), 2)
        stats = self.eng.stats()
        self.assertEqual(stats["chunks"], 2)
        self.assertIn("kb-0001", stats["kbs"])
        self.assertGreaterEqual(stats["inverted_terms"], 1)

    def test_vector_cached_after_index(self):
        self.assertTrue(self.chunks[0].vector)
        marker = ["cached-marker"]
        self.chunks[0].vector = marker
        self.eng.index_chunks([self.chunks[0]])
        self.assertEqual(self.chunks[0].vector, marker)

    def test_delete_by_doc(self):
        self.eng.delete_by_doc("doc-0001")
        self.assertEqual(self.eng.count(), 0)
        self.assertEqual(self.eng.stats()["chunks"], 0)

    def test_three_modes_return_hits(self):
        vector = self.eng.search("线束 报价", ["kb-0001"], mode="vector")
        keyword = self.eng.search("线束 报价", ["kb-0001"], mode="keyword")
        hybrid = self.eng.search("线束 报价", ["kb-0001"], mode="hybrid")
        self.assertTrue(vector and keyword and hybrid)
        self.assertEqual(vector[0][0].id, "chunk-0001")
        self.assertEqual(keyword[0][0].id, "chunk-0001")

    def test_modes_scores_differ(self):
        vector = self.eng.search("线束 报价", ["kb-0001"], mode="vector")
        keyword = self.eng.search("线束 报价", ["kb-0001"], mode="keyword")
        self.assertNotEqual(vector[0][1], keyword[0][1])

    def test_unknown_mode_raises_retrieval_error(self):
        with self.assertRaises(RetrievalError) as ctx:
            self.eng.search("线束", ["kb-0001"], mode="x")
        self.assertIn("unknown retrieval mode: x", str(ctx.exception))


class TestMemoryDocEngineFilters(unittest.TestCase):
    def setUp(self):
        self.eng = MemoryDocEngine()
        self.chunks = [
            _make_chunk("chunk-0001", "线束 报价", doc_id="doc-0001",
                        page_num=1, tokens=10),
            _make_chunk("chunk-0002", "端子 压接", doc_id="doc-0002",
                        page_num=2, tokens=8),
        ]
        self.eng.index_chunks(self.chunks)

    def test_exact_match_filter(self):
        hits = self.eng.search("线束", ["kb-0001"], filters={"doc_id": "doc-0001"})
        self.assertEqual([c.id for c, _ in hits], ["chunk-0001"])

    def test_in_filter(self):
        hits = self.eng.search(
            "端子", ["kb-0001"], filters={"doc_id": {"in": ["doc-0001"]}}
        )
        self.assertEqual([c.id for c, _ in hits], ["chunk-0001"])

    def test_gte_filter(self):
        hits = self.eng.search("端子", ["kb-0001"], filters={"page_num": {"gte": 2}})
        self.assertEqual([c.id for c, _ in hits], ["chunk-0002"])

    def test_lt_filter(self):
        hits = self.eng.search("线束", ["kb-0001"], filters={"tokens": {"lt": 9}})
        self.assertEqual([c.id for c, _ in hits], ["chunk-0002"])

    def test_unknown_field_returns_empty(self):
        hits = self.eng.search("线束", ["kb-0001"], filters={"nonexistent_field": "x"})
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
