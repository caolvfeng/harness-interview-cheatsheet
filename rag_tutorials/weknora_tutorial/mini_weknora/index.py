"""混合索引：BM25 词法 + 向量，RRF 融合，父子 topK 归并。

真实源码锚点
------------
- 真实侧三路检索：全文（ParadeDB/ES）、向量（pgvector/Milvus）、元数据过滤，
  融合与合并在 ``internal/application/service/chat_pipeline/search.go``、
  ``merge.go#L33-L95``（child→parent 解析后按来源 + 类型合并、去重）。
- 父子归并特性对应 PR #5177（见 ``docs/release-v0.9.1-audit.md#L27``）。

mini 简化点
-----------
- BM25 用经典公式（k1=1.2, b=0.75），向量为 ``HashEmbedding`` 产出。
- RRF：``score = sum 1/(k + rank)``，rank 从 1 起。
- ``parent_aware_top_k``：同一 parent_id 的命中合并占一个 topK 槽。
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from .embedding import cosine, tokenize
from .errors import ValidationError

BM25_K1 = 1.2
BM25_B = 0.75


@dataclass
class IndexRecord:
    """进入索引的一条记录。"""

    id: str
    kb_id: str
    tenant_id: str
    vector: List[float] = field(default_factory=list)
    text: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    parent_id: str = ""


class HybridIndex:
    """内存混合索引：维护倒排词表与向量表。"""

    def __init__(self) -> None:
        self.records: Dict[str, IndexRecord] = {}
        self._postings: Dict[str, Dict[str, int]] = defaultdict(dict)  # term -> {doc_id: tf}
        self._doc_len: Dict[str, int] = {}
        self._df: Counter = Counter()

    # -- 写入 ---------------------------------------------------------------
    def add(self, records: Sequence[IndexRecord]) -> None:
        for rec in records:
            if not rec.id:
                raise ValidationError("index record id is empty")
            self.records[rec.id] = rec
            terms = tokenize(rec.text)
            self._doc_len[rec.id] = len(terms)
            tf = Counter(terms)
            for term, count in tf.items():
                self._postings[term][rec.id] = count
            self._df.update(tf.keys())

    def delete(self, ids: Sequence[str]) -> None:
        for rid in ids:
            self.records.pop(rid, None)
            self._doc_len.pop(rid, None)
            for postings in self._postings.values():
                postings.pop(rid, None)

    # -- 过滤 ---------------------------------------------------------------
    def _allowed(self, rec: IndexRecord, filters: Optional[Dict[str, Any]]) -> bool:
        if not filters:
            return True
        if "tenant_id" in filters and rec.tenant_id != filters["tenant_id"]:
            return False
        if "kb_id" in filters and rec.kb_id != filters["kb_id"]:
            return False
        if "kb_ids" in filters and rec.kb_id not in filters["kb_ids"]:
            return False
        return True

    def _avg_len(self) -> float:
        if not self._doc_len:
            return 1.0
        return sum(self._doc_len.values()) / len(self._doc_len)

    # -- BM25 ---------------------------------------------------------------
    def search_keyword(
        self, query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        terms = tokenize(query)
        if not terms:
            return []
        n = len(self.records)
        avg_len = self._avg_len()
        scores: Dict[str, float] = defaultdict(float)
        for term in terms:
            postings = self._postings.get(term, {})
            if not postings:
                continue
            idf = math.log(1 + (n - self._df[term] + 0.5) / (self._df[term] + 0.5))
            for doc_id, tf in postings.items():
                rec = self.records.get(doc_id)
                if rec is None or not self._allowed(rec, filters):
                    continue
                norm = 1 - BM25_B + BM25_B * self._doc_len[doc_id] / max(avg_len, 1)
                scores[doc_id] += idf * (BM25_K1 + 1) * tf / (BM25_K1 * norm + tf)
        ranked = sorted(scores.items(), key=lambda p: (-p[1], p[0]))
        return [self._hit(doc_id, score) for doc_id, score in ranked[:top_k]]

    # -- 向量 ---------------------------------------------------------------
    def search_vector(
        self,
        vector: Sequence[float],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        scored: List[tuple[float, str]] = []
        for rec in self.records.values():
            if not self._allowed(rec, filters):
                continue
            scored.append((cosine(vector, rec.vector), rec.id))
        scored.sort(key=lambda p: (-p[0], p[1]))
        return [self._hit(doc_id, score) for score, doc_id in scored[:top_k]]

    # -- 融合 ---------------------------------------------------------------
    @staticmethod
    def rrf_fuse(rankings: Sequence[Sequence[Dict[str, Any]]], k: int = 60) -> List[Dict[str, Any]]:
        """RRF 融合：每条命中 score = Σ 1/(k+rank)，rank 从 1 起。"""
        fused: Dict[str, Dict[str, Any]] = {}
        agg: Dict[str, float] = defaultdict(float)
        for ranking in rankings:
            for rank, hit in enumerate(ranking, start=1):
                doc_id = hit["id"]
                agg[doc_id] += 1.0 / (k + rank)
                fused.setdefault(doc_id, hit)
        out: List[Dict[str, Any]] = []
        for doc_id, score in sorted(agg.items(), key=lambda p: (-p[1], p[0])):
            hit = dict(fused[doc_id])
            hit["score"] = score
            out.append(hit)
        return out

    def search_hybrid(
        self,
        query: str,
        vector: Sequence[float],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        k: int = 60,
    ) -> List[Dict[str, Any]]:
        keyword = self.search_keyword(query, top_k=top_k, filters=filters)
        vec = self.search_vector(vector, top_k=top_k, filters=filters)
        return self.rrf_fuse([keyword, vec], k=k)[:top_k]

    # -- 父子 topK ----------------------------------------------------------
    @staticmethod
    def parent_aware_top_k(
        hits: Sequence[Dict[str, Any]], parents: Dict[str, List[Dict[str, Any]]], top_k: int
    ) -> List[Dict[str, Any]]:
        """同一 parent_id 的命中合并占一个槽；无 parent_id 的 child 独立成槽。

        ``parents`` 映射 parent_id -> 该父块下的子块命中列表，用于回填父块上下文。
        """
        picked: List[Dict[str, Any]] = []
        seen_parents: set[str] = set()
        for hit in hits:
            parent_id = hit.get("parent_id", "")
            if parent_id:
                if parent_id in seen_parents:
                    continue
                seen_parents.add(parent_id)
            picked.append(hit)
            if len(picked) >= top_k:
                break
        return picked

    # -- 统计 ---------------------------------------------------------------
    def stats(self) -> Dict[str, Any]:
        kb_counts: Counter = Counter(r.kb_id for r in self.records.values())
        return {
            "records": len(self.records),
            "terms": len(self._postings),
            "by_kb": dict(kb_counts),
        }

    # -- 内部 ---------------------------------------------------------------
    def _hit(self, doc_id: str, score: float) -> Dict[str, Any]:
        rec = self.records[doc_id]
        return {
            "id": rec.id,
            "kb_id": rec.kb_id,
            "tenant_id": rec.tenant_id,
            "text": rec.text,
            "parent_id": rec.parent_id,
            "metadata": dict(rec.metadata),
            "score": score,
        }
