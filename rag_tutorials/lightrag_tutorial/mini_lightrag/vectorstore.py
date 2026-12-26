"""向量存储（chunk / entity / relation 三类向量）。

真实源码锚点
------------
- 真实 LightRAG 的向量存储在 ``lightrag/kg/`` 各 VectorStorage 后端（PGVector、
  Milvus、Qdrant、OpenSearch 等），chunk 向量与实体 / 关系向量分桶写入；检索按
  余弦相似度召回，配合阈值过滤。

mini 简化点
-----------
- 向量来自 ``HashEmbedding``，检索在内存里算余弦；结果按分数降序、同分按 id
  升序，保证确定性；阈值默认 0.0。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .embedding import HashEmbedding, cosine
from .errors import ValidationError

KIND_CHUNK = "chunk"
KIND_ENTITY = "entity"
KIND_RELATION = "relation"

#: 默认余弦相似度阈值（低于该值不召回）。
DEFAULT_THRESHOLD: float = 0.0

#: 三类向量桶注册表。
VECTOR_KINDS: List[str] = [KIND_CHUNK, KIND_ENTITY, KIND_RELATION]


class VectorStorage:
    """内存向量存储：按类别分桶，余弦排序召回。

    Args:
        embedding: 确定性嵌入器；缺省构造 ``HashEmbedding()``。
    """

    def __init__(self, embedding: Optional[HashEmbedding] = None) -> None:
        self.embedding = embedding or HashEmbedding()
        self._buckets: Dict[str, Dict[str, Dict[str, Any]]] = {
            kind: {} for kind in VECTOR_KINDS
        }

    def upsert(self, record_id: str, text: str, kind: str, payload: Optional[Dict[str, Any]] = None) -> None:
        """写入一条向量记录；同 id 覆盖。"""
        if kind not in VECTOR_KINDS:
            raise ValidationError(f"unknown vector kind: {kind}")
        self._buckets[kind][record_id] = {
            "text": text,
            "vector": self.embedding.embed(text),
            "payload": dict(payload or {}),
        }

    def query(
        self,
        text: str,
        top_k: int = 5,
        kind: Optional[str] = None,
        threshold: float = DEFAULT_THRESHOLD,
    ) -> List[Dict[str, Any]]:
        """余弦召回；返回 ``{id, text, score, kind, payload}`` 列表（确定性排序）。"""
        if top_k <= 0:
            return []
        query_vec = self.embedding.embed(text)
        buckets = [kind] if kind else VECTOR_KINDS
        # 收集候选并按分数降序、同分按 id 升序排序。
        candidates: List[Dict[str, Any]] = []
        for bucket in buckets:
            if bucket not in self._buckets:
                continue
            for record_id, record in self._buckets[bucket].items():
                score = cosine(query_vec, record["vector"])
                if score >= threshold:
                    candidates.append(
                        {
                            "id": record_id,
                            "text": record["text"],
                            "score": score,
                            "kind": bucket,
                            "payload": record["payload"],
                        }
                    )
        candidates.sort(key=lambda item: (-item["score"], item["id"]))
        return candidates[:top_k]

    def delete(self, record_ids: Sequence[str]) -> int:
        """删除给定 id 的向量记录（跨桶），返回删除条数。"""
        removed = 0
        for record_id in record_ids:
            for bucket in self._buckets.values():
                if record_id in bucket:
                    bucket.pop(record_id, None)
                    removed += 1
        return removed

    def delete_by_doc(self, doc_id: str) -> List[str]:
        """删除属于某文档的 chunk 向量，返回被删 id 列表（排序）。"""
        removed: List[str] = []
        for record_id, record in self._buckets[KIND_CHUNK].items():
            if record["payload"].get("doc_id") == doc_id:
                removed.append(record_id)
        for record_id in removed:
            self._buckets[KIND_CHUNK].pop(record_id, None)
        return sorted(removed)

    def count(self, kind: Optional[str] = None) -> int:
        """记录总数；可按类别统计。"""
        if kind:
            return len(self._buckets.get(kind, {}))
        return sum(len(bucket) for bucket in self._buckets.values())

    def stats(self) -> Dict[str, int]:
        """各类别计数快照（键排序）。"""
        return {kind: len(self._buckets[kind]) for kind in sorted(VECTOR_KINDS)}
