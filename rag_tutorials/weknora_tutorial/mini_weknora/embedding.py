"""确定性哈希嵌入、余弦相似度、词项重排。

真实源码锚点
------------
- 真实侧 embedding 走 ``internal/models`` 下的各 provider embedding 客户端
  （见 ``internal/models/api/embeddings.go``），向量落 pgvector / ParadeDB / Milvus。
- 词法重排对应 rerank provider 客户端（Cohere / Jina / SiliconFlow 等）。

mini 简化点
-----------
- 不接真实向量模型：``HashEmbedding`` 用 token 的 SHA1 分桶得到确定性稀疏向量，
  再 L2 归一化；同一文本跨机结果一致。
- 分词：英文按词、中文按字 + 二元组；重排用词项覆盖率 + 首现位置加权。
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Dict, List, Sequence, Tuple

HASH_DIM = 64

_EN_WORD_RE = re.compile(r"[a-zA-Z0-9]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> List[str]:
    """中英文混合分词。

    - 英文 / 数字：连续字母数字串，转小写；
    - 中文：单字 token + 相邻二元组 token。
    """
    tokens: List[str] = []
    text = text or ""
    en = [w.lower() for w in _EN_WORD_RE.findall(text)]
    tokens.extend(en)
    cjk_chars = [c for c in text if _CJK_RE.match(c)]
    tokens.extend(cjk_chars)
    tokens.extend(a + b for a, b in zip(cjk_chars, cjk_chars[1:]))
    return tokens


def _bucket(token: str, dim: int) -> int:
    digest = hashlib.sha1(token.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % dim


class HashEmbedding:
    """确定性词袋哈希嵌入（L2 归一化）。"""

    def __init__(self, dim: int = HASH_DIM) -> None:
        self.dim = dim

    def embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        tokens = tokenize(text)
        for tok in tokens:
            vec[_bucket(tok, self.dim)] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0:
            return vec
        return [v / norm for v in vec]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """余弦相似度；长度不一致或全零返回 0。"""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class LexicalReranker:
    """词法重排：覆盖率 + 首现位置加权，不接神经重排模型。"""

    def score(self, query: str, text: str) -> float:
        q_tokens = set(tokenize(query))
        t_tokens = tokenize(text)
        if not q_tokens or not t_tokens:
            return 0.0
        t_counter = Counter(t_tokens)
        overlap = sum(t_counter[t] for t in q_tokens if t in t_counter)
        coverage = overlap / len(q_tokens)
        first_positions = [t_tokens.index(t) for t in q_tokens if t in t_tokens]
        position_bonus = 0.0
        if first_positions:
            position_bonus = 1.0 - min(first_positions) / max(len(t_tokens), 1)
        return coverage + 0.2 * position_bonus

    def rerank(self, query: str, texts: Sequence[str]) -> List[Tuple[float, int]]:
        """返回 ``(score, index)`` 按分数降序。"""
        scored = [(self.score(query, text), idx) for idx, text in enumerate(texts)]
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        return scored
