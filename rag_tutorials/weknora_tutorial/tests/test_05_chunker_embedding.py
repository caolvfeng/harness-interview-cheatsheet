# -*- coding: utf-8 -*-
"""chunker.py 五种分块策略；embedding.py 哈希嵌入、余弦、分词、词法重排。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import chunker, embedding  # noqa: E402
from mini_weknora.docreader import ParsedDocument  # noqa: E402
from mini_weknora.entities import ChunkType  # noqa: E402
from mini_weknora.errors import ValidationError  # noqa: E402


def _parsed(markdown: str, tables=None) -> ParsedDocument:
    return ParsedDocument(markdown=markdown, tables=tables or [])


class TestStrategyConfig(unittest.TestCase):
    def test_strategies_exact(self) -> None:
        self.assertEqual(
            chunker.STRATEGIES, ("fixed", "heading", "parent_child", "faq", "table"),
        )

    def test_chunk_config_defaults(self) -> None:
        cfg = chunker.ChunkConfig()
        self.assertEqual(cfg.strategy, "heading")
        self.assertEqual(cfg.chunk_size, 300)
        self.assertEqual(cfg.overlap, 50)
        self.assertEqual(cfg.separators, ["\n\n", "\n", ". "])
        self.assertEqual(cfg.parent_size, 600)

    def test_overlap_ge_size_rejected(self) -> None:
        for strategy in ("fixed", "heading", "parent_child", "faq", "table"):
            with self.assertRaises(ValidationError) as ctx:
                chunker.ChunkConfig(strategy=strategy, chunk_size=20, overlap=20)
            self.assertIn("overlap must be smaller than chunk_size", str(ctx.exception))


class TestHeadingPath(unittest.TestCase):
    def test_nested_path(self) -> None:
        lines = ["# 第一章", "正文", "## 小节一", "## 小节二"]
        self.assertEqual(chunker.heading_path(lines), ["第一章", "小节二"])

    def test_path_resets_on_top_level(self) -> None:
        lines = ["# 一", "## 子", "# 二"]
        self.assertEqual(chunker.heading_path(lines), ["二"])


class TestFaqPairs(unittest.TestCase):
    def test_pairs_extracted(self) -> None:
        md = "Q: 价格多少\nA: 20 万\nQ: 续航多少\nA: 500 km"
        pairs = chunker.faq_pairs_from_md(md)
        self.assertEqual(pairs[0], {"question": "价格多少", "answer": "20 万"})
        self.assertEqual(len(pairs), 2)

    def test_unmatched_q_ignored(self) -> None:
        self.assertEqual(chunker.faq_pairs_from_md("Q: 孤立问题"), [])

    def test_unmatched_a_ignored(self) -> None:
        self.assertEqual(chunker.faq_pairs_from_md("A: 孤立回答"), [])


class TestParentChildHelper(unittest.TestCase):
    def test_groups_and_backfills_parent_id(self) -> None:
        children = [{"content": "a" * 30}, {"content": "b" * 30}, {"content": "c" * 30}]
        parents, out = chunker.make_parent_child(children, chunk_size=30, parent_size=70)
        self.assertEqual(len(parents), 2)
        self.assertEqual({c["parent_id"] for c in out}, {"parent-1", "parent-2"})
        self.assertEqual(parents[0]["parent_id"], "")


class TestChunkDocument(unittest.TestCase):
    def test_fixed_short_single_chunk(self) -> None:
        chunks = chunker.chunk_document(_parsed("短正文"), chunker.ChunkConfig(strategy="fixed"))
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].kind, ChunkType.TEXT.value)

    def test_fixed_long_text_overlap(self) -> None:
        text = "字" * 120
        chunks = chunker.chunk_document(_parsed(text), chunker.ChunkConfig(strategy="fixed", chunk_size=50, overlap=10))
        self.assertGreaterEqual(len(chunks), 2)
        self.assertTrue(chunks[1].content.startswith(chunks[0].content[-10:]))

    def test_heading_strategy_carries_path(self) -> None:
        parsed = _parsed("# 第一章\n\n第一段正文。\n\n# 第二章\n\n第二段正文。")
        chunks = chunker.chunk_document(parsed, chunker.ChunkConfig(strategy="heading", chunk_size=50, overlap=10))
        self.assertEqual({tuple(c.heading_path) for c in chunks}, {("第一章",), ("第二章",)})

    def test_parent_child_produces_parent_and_child(self) -> None:
        parsed = _parsed("# 标题\n\n" + "内容。" * 30)
        chunks = chunker.chunk_document(
            parsed, chunker.ChunkConfig(strategy="parent_child", chunk_size=20, overlap=10, parent_size=40),
        )
        kinds = {c.kind for c in chunks}
        self.assertIn(ChunkType.PARENT_TEXT.value, kinds)
        self.assertIn(ChunkType.TEXT.value, kinds)
        parents = [c for c in chunks if c.kind == ChunkType.PARENT_TEXT.value]
        children = [c for c in chunks if c.kind == ChunkType.TEXT.value]
        self.assertTrue(all(c.parent_id == "" for c in parents))
        self.assertTrue(all(c.parent_id for c in children))
        parent_ids = {c.id for c in parents}
        self.assertTrue(all(c.parent_id in parent_ids for c in children))

    def test_chunk_ids_global_unique_and_formatted(self) -> None:
        import re
        first = chunker.chunk_document(_parsed("第一段独立文档正文内容。"), chunker.ChunkConfig(strategy="fixed"))
        second = chunker.chunk_document(_parsed("第二段又一篇独立文档正文内容。"), chunker.ChunkConfig(strategy="fixed"))
        first_ids = {c.id for c in first}
        second_ids = {c.id for c in second}
        self.assertTrue(first_ids.isdisjoint(second_ids))
        pat = re.compile(r"^chk-\d{4}$")
        self.assertTrue(all(pat.match(c.id) for c in first + second))

    def test_faq_chunk(self) -> None:
        parsed = _parsed("Q: 价格\nA: 20 万")
        chunks = chunker.chunk_document(parsed, chunker.ChunkConfig(strategy="faq"))
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].kind, ChunkType.FAQ.value)
        self.assertIn("Q: 价格", chunks[0].content)

    def test_table_chunk(self) -> None:
        parsed = _parsed("", tables=[[["a", "b"], ["1", "2"]]])
        chunks = chunker.chunk_document(parsed, chunker.ChunkConfig(strategy="table"))
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0].kind, ChunkType.TABLE_SUMMARY.value)
        self.assertEqual(chunks[0].metadata["row"], 0)

    def test_unknown_strategy_raises(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            chunker.chunk_document(_parsed("x"), chunker.ChunkConfig(strategy="nope"))
        self.assertIn("unknown chunk strategy", str(ctx.exception))

    def test_empty_parsed_fixed_is_empty(self) -> None:
        self.assertEqual(chunker.chunk_document(_parsed(""), chunker.ChunkConfig(strategy="fixed")), [])


class TestHashEmbedding(unittest.TestCase):
    def test_dimension(self) -> None:
        self.assertEqual(embedding.HASH_DIM, 64)
        self.assertEqual(len(embedding.HashEmbedding().embed("x")), 64)

    def test_deterministic(self) -> None:
        emb = embedding.HashEmbedding()
        self.assertEqual(emb.embed("比亚迪海豹"), emb.embed("比亚迪海豹"))

    def test_l2_normalized(self) -> None:
        import math
        vec = embedding.HashEmbedding().embed("比亚迪海豹价格")
        self.assertAlmostEqual(math.sqrt(sum(v * v for v in vec)), 1.0, places=6)

    def test_empty_text_zero_vector(self) -> None:
        vec = embedding.HashEmbedding().embed("")
        self.assertEqual(vec, [0.0] * 64)


class TestCosine(unittest.TestCase):
    def test_same_vector_one(self) -> None:
        v = [1.0, 0.0, 0.0]
        self.assertEqual(embedding.cosine(v, v), 1.0)

    def test_zero_vector_zero(self) -> None:
        self.assertEqual(embedding.cosine([0.0, 0.0], [1.0, 1.0]), 0.0)
        self.assertEqual(embedding.cosine([], []), 0.0)

    def test_mismatched_length_zero(self) -> None:
        self.assertEqual(embedding.cosine([1.0], [1.0, 1.0]), 0.0)


class TestTokenize(unittest.TestCase):
    def test_english_lowercased(self) -> None:
        self.assertEqual(embedding.tokenize("The Cat sat 123"), ["the", "cat", "sat", "123"])

    def test_chinese_chars_and_bigrams(self) -> None:
        tokens = embedding.tokenize("比亚迪")
        self.assertIn("比", tokens)
        self.assertIn("亚", tokens)
        self.assertIn("比亚", tokens)

    def test_empty(self) -> None:
        self.assertEqual(embedding.tokenize(""), [])


class TestLexicalReranker(unittest.TestCase):
    def test_ordering(self) -> None:
        rr = embedding.LexicalReranker()
        scored = rr.rerank("海豹价格", ["海豹价格多少", "天气晴朗", "海豹的续航里程"])
        self.assertEqual([idx for _, idx in scored], [0, 2, 1])
        self.assertGreater(scored[0][0], scored[-1][0])

    def test_empty_query_score_zero(self) -> None:
        self.assertEqual(embedding.LexicalReranker().score("", "abc"), 0.0)


if __name__ == "__main__":
    unittest.main()
