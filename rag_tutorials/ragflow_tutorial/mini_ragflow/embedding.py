# -*- coding: utf-8 -*-
"""mini_ragflow.embedding —— 确定性词袋哈希向量 + BM25-lite + token 估算。

真实侧 embedding 走外部模型（`internal/service` 模型驱动 / Infinity 向量索引），
mini 不调用外部模型：哈希袋词向量保证确定性可复现，规则与 langgraph 教程
``demos/_support.py`` 的 tokenize 保持一致（ASCII 词小写 + 中文二元组）。
"""
import hashlib
import math
import re
from typing import Iterable, Sequence

DEFAULT_DIM = 64

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+|[一-鿿]+")


def tokenize(text: str) -> list[str]:
    """中文按字符二元组 + ASCII 单词小写切词（确定性、无第三方依赖）。"""
    toks: list[str] = []
    for m in _TOKEN_RE.finditer(text or ""):
        piece = m.group(0)
        if re.match(r"[A-Za-z0-9]+", piece):
            toks.append(piece.lower())
        else:
            if len(piece) == 1:
                toks.append(piece)
            toks.extend(piece[i:i + 2] for i in range(len(piece) - 1))
    return toks


def hash_embed(text: str, dim: int = DEFAULT_DIM) -> list[float]:
    """确定性哈希袋词向量（sha1(token) → 桶 → 符号 → L2 归一化，4 位小数）。"""
    vec = [0.0] * dim
    for tok in tokenize(text):
        digest = hashlib.sha1(tok.encode("utf-8")).digest()
        idx = digest[0] % dim
        sign = 1.0 if digest[1] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 4) for v in vec]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return round(sum(x * y for x, y in zip(a, b)), 4)


def _doc_text(doc: object) -> str:
    if isinstance(doc, dict):
        return str(doc.get("text", ""))
    return str(doc)


def bm25_scores(
    query: str,
    docs: Iterable[object],
    k1: float = 1.5,
    b: float = 0.75,
) -> list[float]:
    """BM25-lite：返回与 docs 对齐的平行分数列表（无命中记 0.0，4 位小数）。"""
    doc_texts = [_doc_text(d) for d in docs]
    doc_tokens = [tokenize(t) for t in doc_texts]
    n = len(doc_tokens)
    avgdl = sum(len(d) for d in doc_tokens) / max(n, 1)
    df: dict[str, int] = {}
    for d in doc_tokens:
        for tok in set(d):
            df[tok] = df.get(tok, 0) + 1

    q = tokenize(query)
    scores: list[float] = []
    for d in doc_tokens:
        tf: dict[str, int] = {}
        for tok in d:
            tf[tok] = tf.get(tok, 0) + 1
        score = 0.0
        for tok in q:
            if tok not in tf:
                continue
            idf = math.log(1 + (n - df[tok] + 0.5) / (df[tok] + 0.5))
            score += idf * (tf[tok] * (k1 + 1)) / (tf[tok] + k1 * (1 - b + b * len(d) / avgdl))
        scores.append(round(score, 4))
    return scores


def estimate_tokens(text: str) -> int:
    """确定性 token 估算：中文字符≈0.7 token，至少 1。"""
    return max(1, math.ceil(len(text) * 0.7))
