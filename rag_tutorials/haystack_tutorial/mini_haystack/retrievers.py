"""mini_haystack/retrievers.py —— InMemoryBM25Retriever / InMemoryEmbeddingRetriever / DocumentWriter。

对齐真实 haystack 3.6.0：
- ``InMemoryBM25Retriever(document_store, filters=None, top_k=10, scale_score=False, filter_policy=FilterPolicy.REPLACE)``
  ``run(query, filters=None, top_k=None, scale_score=None)`` → ``{"documents": [...]}``；
- ``InMemoryEmbeddingRetriever(document_store, filters=None, top_k=10, scale_score=False, return_embedding=False,
  filter_policy=FilterPolicy.REPLACE)`` ``run(query_embedding, filters=None, top_k=None, scale_score=None,
  return_embedding=None)`` → ``{"documents": [...]}``；
- 运行时参数优先级：``run`` 显式传入 > 构造器默认值；
- ``DocumentWriter(document_store, policy=DuplicatePolicy.NONE)`` ``run(documents, policy=None)`` →
  ``{"documents_written": int}``。
"""
from __future__ import annotations

from typing import Any

from .component import component
from .datatypes import Document
from .document_store import DuplicatePolicy, FilterPolicy, InMemoryDocumentStore, apply_filter_policy


class _BaseRetriever:
    def __init__(
        self,
        document_store: InMemoryDocumentStore,
        filters: dict[str, Any] | None = None,
        top_k: int = 10,
        scale_score: bool = False,
        filter_policy: FilterPolicy | str = FilterPolicy.REPLACE,
    ) -> None:
        if not isinstance(document_store, InMemoryDocumentStore):
            raise TypeError("document_store must be an instance of InMemoryDocumentStore")
        if top_k <= 0:
            raise ValueError(f"top_k must be greater than 0, but got {top_k}")
        self.document_store = document_store
        self.filters = filters
        self.top_k = top_k
        self.scale_score = scale_score
        # 与真实 haystack 3.6.0 一致：原样保存，不做 from_str 归一化。传字符串 "merge" 会静默退化成 REPLACE。
        self.filter_policy = filter_policy

    def _resolve(self, filters: dict[str, Any] | None, top_k: int | None, scale_score: bool | None) -> tuple[dict[str, Any] | None, int, bool]:
        resolved_filters = apply_filter_policy(self.filter_policy, self.filters, filters)
        resolved_top_k = top_k if top_k is not None else self.top_k
        if resolved_top_k < 0:
            raise ValueError(f"top_k must be greater than or equal to 0, but got {resolved_top_k}")
        resolved_scale = scale_score if scale_score is not None else self.scale_score
        return resolved_filters, resolved_top_k, resolved_scale


@component
class InMemoryBM25Retriever(_BaseRetriever):
    def __init__(
        self,
        document_store: InMemoryDocumentStore,
        filters: dict[str, Any] | None = None,
        top_k: int = 10,
        scale_score: bool = False,
        filter_policy: FilterPolicy | str = FilterPolicy.REPLACE,
    ) -> None:
        _BaseRetriever.__init__(self, document_store, filters, top_k, scale_score, filter_policy)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.retrievers.InMemoryBM25Retriever",
            "init_parameters": {
                "document_store": self.document_store.to_dict(),
                "filters": self.filters,
                "top_k": self.top_k,
                "scale_score": self.scale_score,
                "filter_policy": self.filter_policy.value,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InMemoryBM25Retriever":
        p = dict(data.get("init_parameters", {}))
        store = InMemoryDocumentStore.from_dict(p.pop("document_store"))
        if isinstance(p.get("filter_policy"), str):  # 真实侧 from_dict 会做 FilterPolicy.from_str
            p["filter_policy"] = FilterPolicy.from_str(p["filter_policy"])
        return cls(document_store=store, **p)

    @component.output_types(documents=list[Document])
    def run(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int | None = None,
        scale_score: bool | None = None,
    ) -> dict[str, Any]:
        if not isinstance(query, str):
            raise ValueError("query should be a string")
        filters, top_k, scale_score = self._resolve(filters, top_k, scale_score)
        documents = self.document_store.bm25_retrieval(query=query, filters=filters, top_k=top_k, scale_score=scale_score)
        return {"documents": documents}


@component
class InMemoryEmbeddingRetriever(_BaseRetriever):
    def __init__(
        self,
        document_store: InMemoryDocumentStore,
        filters: dict[str, Any] | None = None,
        top_k: int = 10,
        scale_score: bool = False,
        return_embedding: bool = False,
        filter_policy: FilterPolicy | str = FilterPolicy.REPLACE,
    ) -> None:
        _BaseRetriever.__init__(self, document_store, filters, top_k, scale_score, filter_policy)
        self.return_embedding = return_embedding

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.retrievers.InMemoryEmbeddingRetriever",
            "init_parameters": {
                "document_store": self.document_store.to_dict(),
                "filters": self.filters,
                "top_k": self.top_k,
                "scale_score": self.scale_score,
                "return_embedding": self.return_embedding,
                "filter_policy": self.filter_policy.value,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InMemoryEmbeddingRetriever":
        p = dict(data.get("init_parameters", {}))
        store = InMemoryDocumentStore.from_dict(p.pop("document_store"))
        if isinstance(p.get("filter_policy"), str):  # 真实侧 from_dict 会做 FilterPolicy.from_str
            p["filter_policy"] = FilterPolicy.from_str(p["filter_policy"])
        return cls(document_store=store, **p)

    @component.output_types(documents=list[Document])
    def run(
        self,
        query_embedding: list[float],
        filters: dict[str, Any] | None = None,
        top_k: int | None = None,
        scale_score: bool | None = None,
        return_embedding: bool | None = None,
    ) -> dict[str, Any]:
        if not isinstance(query_embedding, list):
            raise ValueError("query_embedding should be a list of floats")
        filters, top_k, scale_score = self._resolve(filters, top_k, scale_score)
        documents = self.document_store.embedding_retrieval(
            query_embedding=query_embedding,
            filters=filters,
            top_k=top_k,
            scale_score=scale_score,
            return_embedding=return_embedding if return_embedding is not None else self.return_embedding,
        )
        return {"documents": documents}


@component
class DocumentWriter:
    def __init__(self, document_store: InMemoryDocumentStore, policy: DuplicatePolicy = DuplicatePolicy.NONE) -> None:
        self.document_store = document_store
        self.policy = policy

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.writers.DocumentWriter",
            "init_parameters": {"document_store": self.document_store.to_dict(), "policy": self.policy.value},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentWriter":
        p = dict(data.get("init_parameters", {}))
        store = InMemoryDocumentStore.from_dict(p.pop("document_store"))
        return cls(document_store=store, policy=DuplicatePolicy(p.get("policy", "none")))

    def warm_up(self) -> None:
        return None

    def close(self) -> None:
        return None

    @component.output_types(documents_written=int)
    def run(self, documents: list[Document], policy: DuplicatePolicy | None = None) -> dict[str, int]:
        if not isinstance(documents, list):
            raise ValueError("DocumentWriter expects a list of Document objects as input.")
        policy = policy or self.policy
        return {"documents_written": self.document_store.write_documents(documents, policy=policy)}