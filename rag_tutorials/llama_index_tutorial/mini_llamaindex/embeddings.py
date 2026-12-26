"""组成 3 · 向量化（离线哈希袋词向量 + 余弦相似度）。

对应真实源码：
- ``llama-index-core/llama_index/core/base/embeddings/base.py``（``BaseEmbedding``）；
- 真实 ``MockEmbedding``（``llms/mock.py`` 同目录旁的 embeddings/mock）是常量向量
  ``[0.5] * embed_dim``，本模块按教程约定替换为哈希袋词向量，以便观察检索排序。

算法与 ``demos/_support.py`` 的 ``DeterministicEmbedding`` 逐位一致：
同一文本 → 同一向量，两条轨道余弦相似度可比到 4 位小数。
"""
from __future__ import annotations

import hashlib
import math

from .llms import tokenize


def hashed_embedding(text: str, dim: int = 16) -> list[float]:
    """哈希袋词向量：每个 token 用 md5 映射到某一维并带符号累加，再 L2 归一化。

    - 符号：``md5(tok)`` 前 8 位十六进制转整数 ``h``，``((h >> 8) & 1) == 0`` 为 +1，否则 -1；
    - 全零向量返回全零；非零向量各分量除以 L2 范数后 ``round(..., 4)``。
    """
    vec = [0.0] * dim
    for tok in tokenize(text):
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dim] += 1.0 if ((h >> 8) & 1) == 0 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return [0.0] * dim
    return [round(v / norm, 4) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """余弦相似度：点积 / (|a|·|b|)；任一零向量返回 0.0；结果 ``round(..., 4)``。"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)


class BaseEmbedding:
    """Embedding 抽象基类（真实：``base/embeddings/base.py`` 同名类）。"""

    def get_text_embedding(self, text: str) -> list[float]:
        raise NotImplementedError

    def get_query_embedding(self, query: str) -> list[float]:
        raise NotImplementedError

    def get_text_embedding_batch(
        self, texts: list[str], show_progress: bool = False
    ) -> list[list[float]]:
        """批量文本向量（真实：``get_text_embedding_batch``，含进度条回调，mini 省略）。"""
        return [self.get_text_embedding(text) for text in texts]

    def get_agg_embedding_from_queries(self, queries: list[str]) -> list[float]:
        """多条查询向量取均值后再 L2 归一化（真实：``mean_agg`` 聚合口径）。"""
        if not queries:
            return []
        embeddings = [self.get_query_embedding(q) for q in queries]
        dim = len(embeddings[0])
        mean_vec = [sum(e[d] for e in embeddings) / len(embeddings) for d in range(dim)]
        norm = math.sqrt(sum(v * v for v in mean_vec))
        if norm == 0.0:
            return [0.0] * dim
        return [round(v / norm, 4) for v in mean_vec]


class MockEmbedding(BaseEmbedding):
    """离线哈希袋词向量（真实 ``MockEmbedding`` 为常量向量，mini 替换为本算法）。"""

    def __init__(self, embed_dim: int = 16) -> None:
        self.embed_dim = embed_dim

    def get_text_embedding(self, text: str) -> list[float]:
        return hashed_embedding(text, self.embed_dim)

    def get_query_embedding(self, query: str) -> list[float]:
        return hashed_embedding(query, self.embed_dim)
