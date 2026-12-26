#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_embedding_chunker.py —— 覆盖 mini_lightrag.embedding 确定性哈希向量与 mini_lightrag.chunker 分块策略。

口径：
- ``HashEmbedding`` 确定性、维度 64、L2 归一化；``cosine`` 对称、6 位小数、边界为 0；
- 四种策略（fix / recursive / vector / paragraph）的块数与长度上限；
- ``ChunkConfig`` 不变量与未知策略的固定错误文案；片段 id / doc_id 由引擎回填。

全部离线，仅用 unittest 标准库。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from mini_lightrag import (  # noqa: E402
    EMBEDDING_DIM,
    ChunkConfig,
    HashEmbedding,
    STRATEGIES,
    STRATEGY_FIX,
    STRATEGY_PARAGRAPH,
    STRATEGY_RECURSIVE,
    STRATEGY_VECTOR,
    cosine,
    embed,
    chunk_document,
)
from mini_lightrag.errors import ValidationError  # noqa: E402


LONG_TEXT = "物流调度系统读取冷藏车厢温度数据并生成建议。" * 40  # 约 800 字
PARA_TEXT = "第一段：云岭生鲜委托星舟物流配送生鲜，全程温控。\n\n第二段：星舟科技提供自动分拣线，每日处理十二万件包裹。"


class TestHashEmbedding(unittest.TestCase):
    """确定性词哈希嵌入器口径。"""

    def test_default_dimension_constant(self) -> None:
        self.assertEqual(EMBEDDING_DIM, 64)

    def test_default_embedder_dim(self) -> None:
        self.assertEqual(HashEmbedding().dim, 64)

    def test_embed_returns_fixed_length_vector(self) -> None:
        vec = HashEmbedding().embed("冷链调度")
        self.assertEqual(len(vec), EMBEDDING_DIM)

    def test_embedding_is_deterministic(self) -> None:
        a = HashEmbedding().embed("星舟物流 分拣线")
        b = HashEmbedding().embed("星舟物流 分拣线")
        self.assertEqual(a, b)

    def test_embed_batch_preserves_order(self) -> None:
        emb = HashEmbedding()
        batch = emb.embed_batch(["冷链", "调度", "车厢"])
        self.assertEqual([len(v) for v in batch], [64, 64, 64])
        self.assertEqual(batch[0], emb.embed("冷链"))

    def test_embed_convenience_function(self) -> None:
        self.assertEqual(embed("混合文本"), HashEmbedding().embed("混合文本"))

    def test_custom_dimension(self) -> None:
        vec = HashEmbedding(dim=16).embed("文本")
        self.assertEqual(len(vec), 16)

    def test_nonpositive_dimension_rejected(self) -> None:
        with self.assertRaises(ValueError):
            HashEmbedding(dim=0)

    def test_vector_is_l2_normalized(self) -> None:
        vec = HashEmbedding().embed("归一化检查文本")
        norm = sum(v * v for v in vec) ** 0.5
        self.assertAlmostEqual(norm, 1.0, places=6)


class TestCosine(unittest.TestCase):
    """余弦相似度口径：对称、自比 1.0、边界 0.0、6 位小数。"""

    def test_self_similarity_is_one(self) -> None:
        vec = HashEmbedding().embed("冷链专线")
        self.assertEqual(cosine(vec, vec), 1.0)

    def test_cosine_is_symmetric(self) -> None:
        a = HashEmbedding().embed("星舟物流")
        b = HashEmbedding().embed("冷藏车厢")
        self.assertEqual(cosine(a, b), cosine(b, a))

    def test_distinct_similarity_within_range(self) -> None:
        a = HashEmbedding().embed("星舟物流 冷链")
        b = HashEmbedding().embed("自动分拣线 设备")
        self.assertGreaterEqual(cosine(a, b), 0.0)
        self.assertLessEqual(cosine(a, b), 1.0)

    def test_unequal_length_returns_zero(self) -> None:
        self.assertEqual(cosine([1.0, 2.0], [1.0]), 0.0)

    def test_zero_vector_returns_zero(self) -> None:
        self.assertEqual(cosine([0.0, 0.0], [1.0, 1.0]), 0.0)

    def test_empty_vector_returns_zero(self) -> None:
        self.assertEqual(cosine([], []), 0.0)


class TestChunkStrategies(unittest.TestCase):
    """四种分块策略的块数、片段结构与长度上限。"""

    def test_strategy_registry_has_four(self) -> None:
        self.assertEqual(
            STRATEGIES, [STRATEGY_FIX, STRATEGY_RECURSIVE, STRATEGY_VECTOR, STRATEGY_PARAGRAPH]
        )

    def test_short_text_single_chunk_each_strategy(self) -> None:
        for strategy in STRATEGIES:
            with self.subTest(strategy=strategy):
                chunks = chunk_document("短文本：星舟物流开通冷链专线。", strategy)
                self.assertEqual(len(chunks), 1)
                self.assertEqual(chunks[0].chunk_order, 0)

    def test_chunk_id_and_doc_id_left_blank(self) -> None:
        chunks = chunk_document("回填检查文本", STRATEGY_FIX)
        self.assertEqual(chunks[0].id, "")
        self.assertEqual(chunks[0].doc_id, "")

    def test_chunk_tokens_positive(self) -> None:
        chunks = chunk_document("温控范围二到八摄氏度", STRATEGY_FIX)
        self.assertGreater(chunks[0].tokens, 0)

    def test_fix_splits_long_text_into_windows(self) -> None:
        cfg = ChunkConfig(chunk_size=100, chunk_overlap=20)
        chunks = chunk_document(LONG_TEXT, STRATEGY_FIX, cfg)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.content), 100)

    def test_recursive_keeps_paragraphs(self) -> None:
        chunks = chunk_document(PARA_TEXT, STRATEGY_RECURSIVE, ChunkConfig(chunk_size=200, chunk_overlap=20))
        self.assertGreaterEqual(len(chunks), 1)

    def test_vector_windows_produce_tokens(self) -> None:
        chunks = chunk_document(LONG_TEXT, STRATEGY_VECTOR, ChunkConfig(chunk_size=50, chunk_overlap=10))
        self.assertGreaterEqual(len(chunks), 1)

    def test_paragraph_preserves_long_paragraph_split(self) -> None:
        chunks = chunk_document(LONG_TEXT, STRATEGY_PARAGRAPH, ChunkConfig(chunk_size=200, chunk_overlap=20))
        self.assertGreaterEqual(len(chunks), 1)

    def test_empty_text_yields_no_chunks(self) -> None:
        for strategy in STRATEGIES:
            with self.subTest(strategy=strategy):
                self.assertEqual(chunk_document("   ", strategy), [])

    def test_chunk_order_increases(self) -> None:
        chunks = chunk_document(LONG_TEXT, STRATEGY_FIX, ChunkConfig(chunk_size=100, chunk_overlap=20))
        self.assertEqual([c.chunk_order for c in chunks], list(range(len(chunks))))


class TestChunkConfigValidation(unittest.TestCase):
    """分块配置不变量与固定错误文案。"""

    def test_overlap_equal_size_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            ChunkConfig(chunk_size=100, chunk_overlap=100).validate()
        self.assertEqual(str(ctx.exception), "overlap must be smaller than chunk_size")

    def test_overlap_greater_size_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            ChunkConfig(chunk_size=80, chunk_overlap=100).validate()
        self.assertEqual(str(ctx.exception), "overlap must be smaller than chunk_size")

    def test_nonpositive_size_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            ChunkConfig(chunk_size=0, chunk_overlap=0).validate()
        self.assertEqual(str(ctx.exception), "chunk_size must be positive")

    def test_negative_overlap_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            ChunkConfig(chunk_size=100, chunk_overlap=-1).validate()
        self.assertEqual(str(ctx.exception), "chunk_overlap must be non-negative")

    def test_unknown_strategy_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            chunk_document("文本", "semantic")
        self.assertEqual(str(ctx.exception), "unknown chunk strategy: semantic")

    def test_unknown_strategy_message_contains_name(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            chunk_document("文本", "vector-rag")
        self.assertEqual(str(ctx.exception), "unknown chunk strategy: vector-rag")


if __name__ == "__main__":
    unittest.main(verbosity=2)
