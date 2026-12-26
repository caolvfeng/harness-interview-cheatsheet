"""mini_haystack/rankers.py —— LostInTheMiddleRanker。

对齐真实 haystack 3.6.0 ``haystack.components.rankers.lost_in_the_middle.LostInTheMiddleRanker``：
- 先按 id 去重（保留分数最高者）；
- 截断 ``top_k`` 后用「插中点」规则重排：``insertion_index = len(indices)//2 + len(indices)%2``；
  这样最相关的文档落在首尾，较弱者落在中间（缓解 LLM 的 lost-in-the-middle 效应）；
- ``word_count_threshold``：按原始相关序累计 ``len(content.split())``，达到阈值即停止（当前文档整篇计入）。

mini 省略：``MetaFieldRanker``、``DocumentCompressor``、``DocumentDownloader`` 等其余 ranker。
"""
from __future__ import annotations

from typing import Any

from .component import component
from .datatypes import Document


def _deduplicate_documents(documents: list[Document]) -> list[Document]:
    """按 id 去重：同一 id 保留 score 更高者（None 视为 -inf）；保持首次出现顺序。"""
    best: dict[str, Document] = {}
    order: list[str] = []
    for doc in documents:
        if doc.id not in best:
            best[doc.id] = doc
            order.append(doc.id)
        else:
            cur = best[doc.id].score if best[doc.id].score is not None else float("-inf")
            new = doc.score if doc.score is not None else float("-inf")
            if new > cur:
                best[doc.id] = doc
    return [best[i] for i in order]


@component
class LostInTheMiddleRanker:
    def __init__(self, word_count_threshold: int | None = None, top_k: int | None = None) -> None:
        if isinstance(word_count_threshold, int) and word_count_threshold <= 0:
            raise ValueError(
                f"Invalid value for word_count_threshold: {word_count_threshold}. word_count_threshold must be > 0."
            )
        if isinstance(top_k, int) and top_k <= 0:
            raise ValueError(f"top_k must be > 0, but got {top_k}")
        self.word_count_threshold = word_count_threshold
        self.top_k = top_k

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.rankers.LostInTheMiddleRanker",
            "init_parameters": {"word_count_threshold": self.word_count_threshold, "top_k": self.top_k},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LostInTheMiddleRanker":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(documents=list[Document])
    def run(
        self, documents: list[Document], top_k: int | None = None, word_count_threshold: int | None = None
    ) -> dict[str, list[Document]]:
        if isinstance(word_count_threshold, int) and word_count_threshold <= 0:
            raise ValueError(
                f"Invalid value for word_count_threshold: {word_count_threshold}. word_count_threshold must be > 0."
            )
        if isinstance(top_k, int) and top_k <= 0:
            raise ValueError(f"top_k must be > 0, but got {top_k}")
        if not documents:
            return {"documents": []}
        if any(doc.content is None for doc in documents):
            raise ValueError("Some provided documents are not textual; LostInTheMiddleRanker can process only text.")
        top_k = top_k or self.top_k
        word_count_threshold = word_count_threshold or self.word_count_threshold
        deduplicated = _deduplicate_documents(documents)
        to_reorder = deduplicated[:top_k] if top_k else deduplicated
        if len(to_reorder) == 1:
            return {"documents": to_reorder}
        word_count = 0
        document_index = list(range(len(to_reorder)))
        lost_in_the_middle_indices = [0]
        if word_count_threshold and to_reorder[0].content:
            word_count = len(to_reorder[0].content.split())
            if word_count >= word_count_threshold:
                return {"documents": [to_reorder[0]]}
        for doc_idx in document_index[1:]:
            insertion_index = len(lost_in_the_middle_indices) // 2 + len(lost_in_the_middle_indices) % 2
            lost_in_the_middle_indices.insert(insertion_index, doc_idx)
            if word_count_threshold and to_reorder[doc_idx].content:
                word_count += len(to_reorder[doc_idx].content.split())
                if word_count >= word_count_threshold:
                    break
        return {"documents": [to_reorder[idx] for idx in lost_in_the_middle_indices]}