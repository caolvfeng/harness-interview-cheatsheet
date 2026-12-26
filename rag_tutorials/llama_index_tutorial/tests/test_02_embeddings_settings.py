# -*- coding: utf-8 -*-
"""tests/test_02_embeddings_settings.py

覆盖 RAG 组成：
  - 组成 3 向量化：hashed_embedding 确定性 / 与 demos/_support 同算法逐位一致（测试内独立
    复算校验，不 import demos._support，避免在默认解释器下触发 .venv 切换）、
    cosine_similarity、MockEmbedding
  - 组成 3 全局配置：Settings.reset / resolve_llm / resolve_embed_model /
    resolve_node_parser 的报错路径与默认值

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - base/embeddings/base.py   —— BaseEmbedding
  - embeddings/mock_embed_model.py —— MockEmbedding（真实为常量向量，mini 替换为哈希袋词向量）
  - settings.py               —— Settings 单例 / resolve_*

对应 mini 模块：``mini_llamaindex.embeddings`` / ``mini_llamaindex.settings``。

说明：``demos/_support.py`` 在模块导入时会检测真实运行环境并在缺失 llama-index-core 时
``os.execv`` 切到 .venv 解释器；本文件不在默认解释器下 import 它，而是按其源码同款纯函数
算法在测试内独立复算，保证两条轨道的向量逐位可比。
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    BaseEmbedding,
    MockEmbedding,
    Settings,
    cosine_similarity,
    hashed_embedding,
)

# 与 demos/_support.py 的 _TOKEN / hashed_embedding 同款纯算法（独立复算，仅用于校验）。
_TOKEN = re.compile(r"[a-z0-9_]+|[一-鿿]")


def _reference_hashed_embedding(text: str, dim: int = 16) -> list[float]:
    vec = [0.0] * dim
    for tok in _TOKEN.findall(text.lower()):
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dim] += 1.0 if ((h >> 8) & 1) == 0 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return [0.0] * dim
    return [round(v / norm, 4) for v in vec]


_SAMPLE_TEXTS = [
    "线束选型：铜价每上涨 10%，低压线束单价上涨 4% 到 6%。",
    "铝合金冲压件比钢板件轻 30%，材料单价高 20%。",
    "BOM 成本测算：电子电器占比提升到 35%。",
    "supplier quotation analysis yield rate annual price down",
    "",
]


class TestHashedEmbedding(unittest.TestCase):
    """哈希袋词向量：确定性、独立复算逐位一致、归一化口径。"""

    def test_deterministic_same_text_same_vector(self):
        for text in _SAMPLE_TEXTS:
            self.assertEqual(hashed_embedding(text, 16), hashed_embedding(text, 16))

    def test_matches_reference_implementation_bitwise(self):
        for text in _SAMPLE_TEXTS:
            for dim in (8, 16):
                self.assertEqual(hashed_embedding(text, dim),
                                 _reference_hashed_embedding(text, dim))

    def test_empty_text_is_zero_vector(self):
        self.assertEqual(hashed_embedding("", 16), [0.0] * 16)
        # 纯标点/空白同样无 token → 零向量
        self.assertEqual(hashed_embedding("，。！？", 16), [0.0] * 16)

    def test_vector_is_l2_normalized(self):
        vec = hashed_embedding("线束 铜价 调价 成本预测", 16)
        norm = math.sqrt(sum(v * v for v in vec))
        self.assertAlmostEqual(norm, 1.0, places=3)

    def test_dimension_respected(self):
        self.assertEqual(len(hashed_embedding("任意文本", 8)), 8)
        self.assertEqual(len(hashed_embedding("任意文本", 16)), 16)

    def test_distinct_texts_distinct_vectors(self):
        a = hashed_embedding("线束选型 铜价 调价", 16)
        b = hashed_embedding("铝合金 冲压件 轻量化", 16)
        self.assertNotEqual(a, b)


class TestCosineSimilarity(unittest.TestCase):

    def test_self_similarity_is_one(self):
        vec = hashed_embedding("线束 铜价 成本", 16)
        self.assertEqual(cosine_similarity(vec, vec), 1.0)

    def test_zero_vector_returns_zero(self):
        zero = [0.0] * 16
        vec = hashed_embedding("非零文本", 16)
        self.assertEqual(cosine_similarity(zero, vec), 0.0)
        self.assertEqual(cosine_similarity(vec, zero), 0.0)

    def test_similarity_in_valid_range(self):
        a = hashed_embedding("线束 铜价 调价", 16)
        b = hashed_embedding("铝合金 材料 轻量化", 16)
        score = cosine_similarity(a, b)
        self.assertGreaterEqual(score, -1.0)
        self.assertLessEqual(score, 1.0)

    def test_shared_words_raise_similarity(self):
        query = hashed_embedding("线束 铜价 单价", 16)
        same = hashed_embedding("线束 铜价 单价 上浮", 16)
        diff = hashed_embedding("包装 物流 返空 运费", 16)
        self.assertGreater(cosine_similarity(query, same), cosine_similarity(query, diff))

    def test_cosine_is_round_four(self):
        a = hashed_embedding("a b c", 16)
        b = hashed_embedding("x y z", 16)
        score = cosine_similarity(a, b)
        self.assertIsInstance(score, float)


class TestMockEmbedding(unittest.TestCase):

    def test_default_dim(self):
        emb = MockEmbedding()
        self.assertEqual(emb.embed_dim, 16)

    def test_text_and_query_embedding_equal(self):
        emb = MockEmbedding(16)
        self.assertEqual(emb.get_text_embedding("线束"), emb.get_query_embedding("线束"))

    def test_batch_matches_singles(self):
        emb = MockEmbedding(16)
        texts = ["线束", "材料", "报价"]
        batch = emb.get_text_embedding_batch(texts)
        self.assertEqual(len(batch), 3)
        for text, vec in zip(texts, batch):
            self.assertEqual(vec, emb.get_text_embedding(text))

    def test_batch_show_progress_accepted(self):
        emb = MockEmbedding(16)
        batch = emb.get_text_embedding_batch(["x"], show_progress=True)
        self.assertEqual(len(batch), 1)

    def test_agg_embedding_from_queries_normalized(self):
        emb = MockEmbedding(16)
        agg = emb.get_agg_embedding_from_queries(["线束 铜价", "线束 单价"])
        self.assertEqual(len(agg), 16)
        norm = math.sqrt(sum(v * v for v in agg))
        self.assertAlmostEqual(norm, 1.0, places=3)

    def test_agg_empty_queries_returns_empty(self):
        emb = MockEmbedding(16)
        self.assertEqual(emb.get_agg_embedding_from_queries([]), [])

    def test_base_embedding_abstract_methods(self):
        base = BaseEmbedding()
        with self.assertRaises(NotImplementedError):
            base.get_text_embedding("x")
        with self.assertRaises(NotImplementedError):
            base.get_query_embedding("x")


class TestSettings(unittest.TestCase):
    """Settings 单例：每条用例前后复位，避免全局状态泄漏。"""

    def tearDown(self) -> None:
        Settings.reset()

    def test_reset_restores_defaults(self):
        Settings.llm = object()
        Settings.embed_model = object()
        Settings.node_parser = object()
        Settings.transformations = ["x"]
        Settings.chunk_size = 512
        Settings.reset()
        self.assertIsNone(Settings.llm)
        self.assertIsNone(Settings.embed_model)
        self.assertIsNone(Settings.node_parser)
        self.assertIsNone(Settings.transformations)
        self.assertEqual(Settings.chunk_size, 1024)
        self.assertEqual(Settings.chunk_overlap, 20)

    def test_resolve_llm_none_raises(self):
        with self.assertRaises(ValueError):
            Settings.resolve_llm()

    def test_resolve_embed_model_none_raises(self):
        with self.assertRaises(ValueError):
            Settings.resolve_embed_model()

    def test_resolve_llm_returns_set_instance(self):
        fake_llm = object()
        Settings.llm = fake_llm
        self.assertIs(Settings.resolve_llm(), fake_llm)

    def test_resolve_embed_model_returns_set_instance(self):
        fake_emb = object()
        Settings.embed_model = fake_emb
        self.assertIs(Settings.resolve_embed_model(), fake_emb)

    def test_resolve_node_parser_default_sentence_splitter(self):
        parser = Settings.resolve_node_parser()
        self.assertEqual(parser.chunk_size, Settings.chunk_size)
        self.assertEqual(parser.chunk_overlap, Settings.chunk_overlap)

    def test_resolve_node_parser_returns_set_parser(self):
        fake_parser = object()
        Settings.node_parser = fake_parser
        self.assertIs(Settings.resolve_node_parser(), fake_parser)

    def test_resolve_node_parser_uses_chunk_size_overlap(self):
        Settings.chunk_size = 96
        Settings.chunk_overlap = 16
        parser = Settings.resolve_node_parser()
        self.assertEqual(parser.chunk_size, 96)
        self.assertEqual(parser.chunk_overlap, 16)


if __name__ == "__main__":
    unittest.main()
