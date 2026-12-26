"""确定性哈希向量嵌入（教学镜像）。

真实源码锚点
------------
- 真实 LightRAG 的 embedding 走 ``lightrag/llm/`` 下配置的 embedding provider
  （OpenAI / 本地 sentence-transformers / 自定义），向量写入 ``VectorStorage``；
  检索按余弦相似度排序。

mini 简化点
-----------
- 不联网、不加载模型：用 token 字符 n-gram 的稳定哈希落到固定维度桶，得到
  确定性稠密向量；同一段文本两次嵌入逐分量一致，可复现快照。
- 维度固定 64；余弦相似度四舍五入到 6 位小数，避免浮点漂移污染断言。
"""

from __future__ import annotations

import hashlib
import math
from typing import List, Sequence

EMBEDDING_DIM: int = 64
"""默认向量维度（对应真实侧 embedding 模型配置的 ``dim``）。"""


def _tokenize(text: str) -> List[str]:
    """切分教学词项：英文按单词、中文按单字，统一小写。"""
    import re
    import unicodedata

    text = unicodedata.normalize("NFKC", text).lower()
    words = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", text)
    return [w for w in words if w.strip()]


class HashEmbedding:
    """词哈希确定性嵌入器。

    机制：对每个词项取字符 bigram（单词不足 bigram 时取整词），用 SHA-256
    摘要取模落到 ``dim`` 个桶，桶内累加；最后 L2 归一化。与真实侧 bag-of-words
    嵌入思路相近，只是不训练权重。

    Args:
        dim: 向量维度，默认 64，必须为正整数。
    """

    def __init__(self, dim: int = EMBEDDING_DIM) -> None:
        if dim <= 0:
            raise ValueError("embedding dim must be positive")
        self.dim: int = dim

    def embed(self, text: str) -> List[float]:
        """返回定长归一化向量（``list[float]``，长度 ``dim``）。"""
        vec: List[float] = [0.0] * self.dim
        tokens = _tokenize(text)
        for tok in tokens:
            pieces = [tok] if len(tok) <= 1 else [tok[i : i + 2] for i in range(len(tok) - 1)]
            for piece in pieces:
                digest = hashlib.sha256(piece.encode("utf-8")).hexdigest()
                bucket = int(digest[:8], 16) % self.dim
                vec[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec

    def embed_batch(self, texts: Sequence[str]) -> List[List[float]]:
        """批量嵌入，保持输入顺序（教学便利，真实侧多为异步批量接口）。"""
        return [self.embed(t) for t in texts]


def embed(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """便捷函数：默认 ``HashEmbedding(dim).embed(text)``。"""
    return HashEmbedding(dim).embed(text)


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """两个向量的余弦相似度，四舍五入到 6 位小数。

    长度不一致时返回 0.0；零向量与任何向量相似度为 0.0。
    """
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return round(dot / (na * nb), 6)
