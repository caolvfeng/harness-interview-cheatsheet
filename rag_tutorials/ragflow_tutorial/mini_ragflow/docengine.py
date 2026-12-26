# -*- coding: utf-8 -*-
"""mini_ragflow.docengine —— 文档引擎抽象与内存实现。

真实侧引擎抽象在 `internal/engine`（Infinity / Elasticsearch / OpenSearch 等后端），
承担向量+全文写入、删除、过滤与召回；mini 的 ``MemoryDocEngine`` 用倒排索引 + 哈希
向量在内存复刻同一套接口语义。
"""
from abc import ABC, abstractmethod
from typing import Any, Optional

from .embedding import bm25_scores, cosine, hash_embed, tokenize
from .entities import Chunk
from .errors import RetrievalError

_ALLOWED_FILTER_FIELDS = {"page_num", "tokens", "doc_id", "kb_id"}


def _resolve_field(chunk: Chunk, field: str) -> Any:
    if field in chunk.metadata:
        return chunk.metadata[field]
    return getattr(chunk, field, None)


def _match_filter(chunk: Chunk, filters: dict[str, Any]) -> bool:
    for field, condition in filters.items():
        value = _resolve_field(chunk, field)
        if isinstance(condition, dict):
            if "in" in condition:
                if value not in condition["in"]:
                    return False
            elif "gte" in condition:
                if not isinstance(value, (int, float)) or value < condition["gte"]:
                    return False
            elif "lt" in condition:
                if not isinstance(value, (int, float)) or value >= condition["lt"]:
                    return False
            else:
                return False
        elif value != condition:
            return False
    return True


class DocEngine(ABC):
    """文档引擎接口：索引、删除、检索、统计。"""

    @abstractmethod
    def index_chunks(self, chunks: list[Chunk]) -> None:
        """写入分块（含向量与倒排）。"""

    @abstractmethod
    def delete_by_doc(self, doc_id: str) -> None:
        """删除某文档的全部分块。"""

    @abstractmethod
    def search(
        self,
        query: str,
        kb_ids: Optional[list[str]] = None,
        top_k: int = 8,
        mode: str = "hybrid",
        vector_weight: float = 0.3,
        keyword_weight: float = 0.7,
        similarity_threshold: float = 0.0,
        filters: Optional[dict[str, Any]] = None,
        rerank: bool = False,
    ) -> list[tuple[Chunk, float]]:
        """召回 top-k 分块与分数。"""

    @abstractmethod
    def count(self) -> int:
        """分块总数。"""

    @abstractmethod
    def stats(self) -> dict[str, Any]:
        """引擎统计信息。"""


class MemoryDocEngine(DocEngine):
    """内存倒排 + 哈希向量引擎。"""

    def __init__(self) -> None:
        self._chunks: dict[str, Chunk] = {}
        self._inverted: dict[str, set[str]] = {}

    def index_chunks(self, chunks: list[Chunk]) -> None:
        for chunk in chunks:
            if not chunk.vector:
                chunk.vector = hash_embed(chunk.content)
            self._chunks[chunk.id] = chunk
            for tok in tokenize(chunk.content):
                self._inverted.setdefault(tok, set()).add(chunk.id)

    def delete_by_doc(self, doc_id: str) -> None:
        doomed = [cid for cid, c in self._chunks.items() if c.doc_id == doc_id]
        for cid in doomed:
            self._chunks.pop(cid, None)
        for tok, ids in self._inverted.items():
            ids.difference_update(doomed)

    # ── 内部打分 ──────────────────────────────────────────────────────

    @staticmethod
    def _normalize(scores: list[float]) -> list[float]:
        lo, hi = min(scores), max(scores)
        if hi - lo <= 1e-9:
            return [round(s, 4) for s in scores]
        return [round((s - lo) / (hi - lo), 4) for s in scores]

    def _candidates(
        self,
        kb_ids: Optional[list[str]],
        filters: Optional[dict[str, Any]],
    ) -> list[Chunk]:
        allowed = set(kb_ids) if kb_ids else None
        result: list[Chunk] = []
        for chunk in sorted(self._chunks.values(), key=lambda c: c.id):
            if allowed is not None and chunk.kb_id not in allowed:
                continue
            if filters and not _match_filter(chunk, filters):
                continue
            result.append(chunk)
        return result

    def search(
        self,
        query: str,
        kb_ids: Optional[list[str]] = None,
        top_k: int = 8,
        mode: str = "hybrid",
        vector_weight: float = 0.3,
        keyword_weight: float = 0.7,
        similarity_threshold: float = 0.0,
        filters: Optional[dict[str, Any]] = None,
        rerank: bool = False,
    ) -> list[tuple[Chunk, float]]:
        if mode not in ("hybrid", "vector", "keyword"):
            raise RetrievalError(f"unknown retrieval mode: {mode}")

        candidates = self._candidates(kb_ids, filters)
        if not candidates:
            return []

        q_vector = hash_embed(query)
        vector_scores = [cosine(q_vector, c.vector) for c in candidates]
        keyword_scores = bm25_scores(query, [c.content for c in candidates])

        if mode == "vector":
            combined = vector_scores
        elif mode == "keyword":
            combined = keyword_scores
        else:
            v_norm = self._normalize(vector_scores)
            k_norm = self._normalize(keyword_scores)
            combined = [
                round(vector_weight * v + keyword_weight * k, 4)
                for v, k in zip(v_norm, k_norm)
            ]

        if rerank:
            q_tokens = set(tokenize(query))
            reranked: list[float] = []
            for chunk, score in zip(candidates, combined):
                c_tokens = set(tokenize(chunk.content))
                coverage = len(q_tokens & c_tokens) / max(len(q_tokens), 1)
                bonus = 0.1 if any(tok in chunk.content for tok in q_tokens) else 0.0
                reranked.append(round(score * 0.2 + coverage + bonus, 4))
            combined = reranked

        scored = [
            (chunk, round(score, 4))
            for chunk, score in zip(candidates, combined)
            if score >= similarity_threshold
        ]
        scored.sort(key=lambda item: (-item[1], item[0].id))
        return scored[:top_k]

    def count(self) -> int:
        return len(self._chunks)

    def stats(self) -> dict[str, Any]:
        kbs = sorted({c.kb_id for c in self._chunks.values()})
        tokens = [c.tokens for c in self._chunks.values()]
        return {
            "chunks": len(self._chunks),
            "kbs": kbs,
            "avg_tokens": round(sum(tokens) / len(tokens), 4) if tokens else 0.0,
            "inverted_terms": len(self._inverted),
        }
