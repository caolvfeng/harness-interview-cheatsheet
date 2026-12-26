# -*- coding: utf-8 -*-
"""mini_ragflow.retrieval —— 多路召回、RRF / 加权融合、启发式重排。

真实侧召回与融合在 `internal/rag`（向量召回、全文召回、RRF、rerank 模型、阈值过滤）；
mini 复刻 RRF、加权融合与启发式重排的确定性版本，stats 固定键供讲义与测试断言。
"""
from dataclasses import dataclass, field
from typing import Any, Optional

from .embedding import tokenize
from .entities import Chunk


@dataclass
class RetrievalResult:
    """检索结果：分块、平行分数与统计信息。"""

    chunks: list[Chunk]
    scores: list[float]
    stats: dict[str, Any] = field(default_factory=dict)


def rrf_fuse(rankings: dict[str, list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion：``score = Σ 1/(k + rank)``，rank 从 1 起。"""
    scores: dict[str, float] = {}
    for ranking in rankings.values():
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [(cid, round(score, 4)) for cid, score in ordered]


def _minmax(values: list[float]) -> list[float]:
    lo, hi = min(values), max(values)
    if hi - lo <= 1e-9:
        return [0.0 for _ in values]
    return [(v - lo) / (hi - lo) for v in values]


def weighted_fuse(
    vector_hits: list[tuple[str, float]],
    keyword_hits: list[tuple[str, float]],
    vector_weight: float = 0.3,
    keyword_weight: float = 0.7,
) -> list[tuple[str, float]]:
    """加权融合：两路分数各自 min-max 归一到 0–1，缺项记 0。"""
    v_map = dict(vector_hits)
    k_map = dict(keyword_hits)
    all_ids = sorted(set(v_map) | set(k_map))
    v_norm = _minmax([v_map.get(cid, 0.0) for cid in all_ids])
    k_norm = _minmax([k_map.get(cid, 0.0) for cid in all_ids])
    combined = [
        (cid, round(vector_weight * v + keyword_weight * k, 4))
        for cid, v, k in zip(all_ids, v_norm, k_norm)
    ]
    combined.sort(key=lambda item: (-item[1], item[0]))
    return combined


def rerank(
    query: str,
    chunks: list[Chunk],
    scores: Optional[list[float]] = None,
) -> list[tuple[Chunk, float]]:
    """启发式重排：query 词覆盖比例 + 连续短语 bonus 0.1 + 原分 ×0.2。"""
    q_tokens = set(tokenize(query))
    base = scores if scores is not None else [0.0] * len(chunks)
    reranked: list[tuple[Chunk, float]] = []
    for chunk, base_score in zip(chunks, base):
        c_tokens = set(tokenize(chunk.content))
        coverage = len(q_tokens & c_tokens) / max(len(q_tokens), 1)
        bonus = 0.1 if any(tok in chunk.content for tok in q_tokens) else 0.0
        score = round(base_score * 0.2 + coverage + bonus, 4)
        reranked.append((chunk, score))
    reranked.sort(key=lambda item: (-item[1], item[0].id))
    return reranked


def hybrid_search(
    engine: Any,
    query: str,
    kb_ids: Optional[list[str]],
    top_k: int = 8,
    mode: str = "hybrid",
    vector_weight: float = 0.3,
    keyword_weight: float = 0.7,
    similarity_threshold: float = 0.0,
    rerank: bool = False,
    filters: Optional[dict[str, Any]] = None,
) -> RetrievalResult:
    """多路召回 + 融合 + 阈值过滤，返回 ``RetrievalResult``。"""
    vector_hits = engine.search(
        query, kb_ids, top_k=top_k, mode="vector", filters=filters,
    )
    keyword_hits = engine.search(
        query, kb_ids, top_k=top_k, mode="keyword", filters=filters,
    )
    fused = engine.search(
        query,
        kb_ids,
        top_k=top_k,
        mode=mode,
        vector_weight=vector_weight,
        keyword_weight=keyword_weight,
        similarity_threshold=similarity_threshold,
        filters=filters,
        rerank=rerank,
    )
    stats = {
        "vector_hits": len(vector_hits),
        "keyword_hits": len(keyword_hits),
        "fused": len(fused),
        "kept": len(fused),
        "rerank": 1 if rerank else 0,
    }
    return RetrievalResult(
        chunks=[chunk for chunk, _ in fused],
        scores=[score for _, score in fused],
        stats=stats,
    )
