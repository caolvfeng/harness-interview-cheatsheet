"""mini_haystack/joiners.py —— DocumentJoiner（多路检索结果合并）。

对齐真实 haystack 3.6.0 的 ``haystack.components.joiners.document_joiner.DocumentJoiner``：
- ``JoinMode``: CONCATENATE / MERGE / RECIPROCAL_RANK_FUSION / DISTRIBUTION_BASED_RANK_FUSION
  （mini 省略 ``MERGE_EMBEDDINGS``）；
- ``CONCATENATE``：按 id 去重，保留最高分；
- ``MERGE``：加权分求和（权重按 ``w / sum(weights)`` 归一化，默认均分）；
- ``RECIPROCAL_RANK_FUSION``：k=61，每条列表每个文档按 ``(weight * len(lists)) / (k + rank)`` 累加，
  最后整体除以 ``len(lists) / k``；
- 结果按 score 降序（None 当负无穷），可再截断 ``top_k``。

mini 简化：文档分数直接写在新 Document 副本上（不改调用方对象）；``sort_by_score`` 固定开启。
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from enum import Enum
from typing import Any

from .component import Variadic, component
from .datatypes import Document, replace_document

RRF_K = 61


class JoinMode(Enum):
    CONCATENATE = "concatenate"
    MERGE = "merge"
    RECIPROCAL_RANK_FUSION = "reciprocal_rank_fusion"
    DISTRIBUTION_BASED_RANK_FUSION = "distribution_based_rank_fusion"

    def __str__(self) -> str:
        return self.value


def _reciprocal_rank_fusion(document_lists: list[list[Document]], weights: list[float]) -> list[Document]:
    # 与真实 haystack.utils.misc._reciprocal_rank_fusion 逐行对齐：
    # k=61；rank 从 0 开始；scores[doc.id] += (weight * len(lists)) / (k + rank)；最后整体 /= len(lists)/k。
    k = RRF_K
    scores_map: dict[str, float] = defaultdict(float)
    documents_map: dict[str, Document] = {}
    for doc_list, weight in zip(document_lists, weights):
        for rank, doc in enumerate(doc_list):
            scores_map[doc.id] += (weight * len(document_lists)) / (k + rank)
            documents_map[doc.id] = doc
    for _id in scores_map:
        scores_map[_id] /= len(document_lists) / k
    return [replace_document(doc, score=scores_map[doc.id]) for doc in documents_map.values()]


def _concatenate(document_lists: list[list[Document]]) -> list[Document]:
    by_id: dict[str, Document] = {}
    order: list[str] = []
    for doc_list in document_lists:
        for doc in doc_list:
            existing = by_id.get(doc.id)
            if existing is None:
                by_id[doc.id] = replace_document(doc)
                order.append(doc.id)
            elif _score_of(doc) > _score_of(existing):
                by_id[doc.id] = replace_document(doc)
    return [by_id[i] for i in order]


def _score_of(doc: Document) -> float:
    return doc.score if doc.score is not None else float("-inf")


def _merge(document_lists: list[list[Document]], weights: list[float]) -> list[Document]:
    by_id: dict[str, Document] = {}
    scores: dict[str, float] = defaultdict(float)
    for doc_list, weight in zip(document_lists, weights):
        for doc in doc_list:
            if doc.id not in by_id:
                by_id[doc.id] = replace_document(doc)
            scores[doc.id] += _score_of(doc) * weight
    return [replace_document(by_id[i], score=scores[i]) for i in by_id]


@component
class DocumentJoiner:
    def __init__(self, join_mode: JoinMode | str = JoinMode.CONCATENATE, weights: list[float] | None = None, top_k: int | None = None) -> None:
        if isinstance(join_mode, str):
            try:
                join_mode = JoinMode(join_mode)
            except ValueError as e:
                raise ValueError(f"Invalid join_mode '{join_mode}'.") from e
        if join_mode is JoinMode.DISTRIBUTION_BASED_RANK_FUSION:
            raise ValueError("DISTRIBUTION_BASED_RANK_FUSION is not supported in mini DocumentJoiner.")
        if weights is not None and (join_mode is not JoinMode.MERGE or join_mode is JoinMode.RECIPROCAL_RANK_FUSION):
            pass
        if top_k is not None and top_k < 0:
            raise ValueError(f"top_k must be >= 0, got {top_k}")
        self.join_mode = join_mode
        self.weights = weights
        self.top_k = top_k

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.joiners.DocumentJoiner",
            "init_parameters": {"join_mode": self.join_mode.value, "weights": self.weights, "top_k": self.top_k},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentJoiner":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(documents=list[Document])
    def run(self, documents: Variadic[list[Document]], top_k: int | None = None) -> dict[str, Any]:
        """documents: 多路上游（Variadic），每个上游输出 ``list[Document]``。"""
        document_lists = [d for d in documents if d is not None]
        top_k = top_k if top_k is not None else self.top_k
        if top_k is not None and top_k < 0:
            raise ValueError(f"top_k must be >= 0, got {top_k}")
        if not document_lists:
            return {"documents": []}
        weights = list(self.weights) if self.weights is not None else [1.0 / len(document_lists)] * len(document_lists)
        if len(weights) != len(document_lists):
            raise ValueError("The number of weights must match the number of document lists.")
        total = sum(weights) or 1.0
        weights = [w / total for w in weights]
        if self.join_mode is JoinMode.CONCATENATE:
            joined = _concatenate(document_lists)
        elif self.join_mode is JoinMode.MERGE:
            joined = _merge(document_lists, weights)
        else:
            joined = _reciprocal_rank_fusion(document_lists, weights)
        joined = sorted(joined, key=_score_of, reverse=True)
        if top_k is not None:
            joined = joined[:top_k]
        return {"documents": joined}


def deepcopy_documents(documents: list[Document]) -> list[Document]:
    return deepcopy(documents)