"""mini_haystack/embedders.py —— 确定性 Mock 嵌入器（零依赖，无网络）。

对齐真实 haystack 3.6.0 的 ``MockDocumentEmbedder`` / ``MockTextEmbedder`` / ``mock_utils``：
- ``_deterministic_embedding(text, dimension)``：sha256(text) 取前 8 字节大端整数作 seed → ``random.Random(seed)``
  生成 dimension 个 uniform(-1,1) → L2 归一化（**与真实侧逐位一致**，可用于快照比对）；
- ``embedding``（固定向量）> ``embedding_fn``（函数）> 确定性伪随机，三选一优先级；
- 文档嵌入文本 = ``prefix + embedding_separator.join(meta 值 + [content]) + suffix``；
- ``meta`` 输出：``{"model": model, "usage": {"prompt_tokens": n, "total_tokens": n}}``（n = 按空白切词数）；
- ``run(documents)`` 返回 ``{"documents": [replace(doc, embedding=...)], "meta": {...}}``。
"""
from __future__ import annotations

import hashlib
import math
import random
from typing import Any, Callable

from .component import component
from .datatypes import Document, replace_document

EmbeddingFn = Callable[[str], list[float]]


def _l2_normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0.0:
        return vector
    return [v / norm for v in vector]


def _deterministic_embedding(text: str, dimension: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    seed = int.from_bytes(digest[:8], "big")
    rng = random.Random(seed)
    vector = [rng.uniform(-1.0, 1.0) for _ in range(dimension)]
    return _l2_normalize(vector)


def _coerce_embedding(value: Any, *, name: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or not all(isinstance(item, (int, float)) for item in value):
        raise TypeError(f"{name} must be a sequence of numbers, got {type(value)}.")
    if len(value) == 0:
        raise ValueError(f"{name} must not be empty.")
    return [float(item) for item in value]


def _estimate_usage(texts: list[str]) -> dict[str, int]:
    prompt_tokens = sum(len(text.split()) for text in texts)
    return {"prompt_tokens": prompt_tokens, "total_tokens": prompt_tokens}


@component
class MockDocumentEmbedder:
    """确定性文档嵌入器：同样的文本永远得到同样的单位向量。"""

    def __init__(
        self,
        embedding: list[float] | None = None,
        embedding_fn: EmbeddingFn | None = None,
        dimension: int = 768,
        model: str = "mock-model",
        meta: dict[str, Any] | None = None,
        prefix: str = "",
        suffix: str = "",
        meta_fields_to_embed: list[str] | None = None,
        embedding_separator: str = "\n",
    ) -> None:
        if embedding is not None and embedding_fn is not None:
            raise ValueError("Only one of 'embedding' or 'embedding_fn' can be set.")
        if embedding is None and embedding_fn is None and dimension <= 0:
            raise ValueError("'dimension' must be a positive integer.")
        self.embedding = _coerce_embedding(embedding, name="'embedding'") if embedding is not None else None
        self.embedding_fn = embedding_fn
        self.dimension = dimension
        self.model = model
        self.meta = meta
        self.prefix = prefix
        self.suffix = suffix
        self.meta_fields_to_embed = list(meta_fields_to_embed) if meta_fields_to_embed else []
        self.embedding_separator = embedding_separator

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.embedders.MockDocumentEmbedder",
            "init_parameters": {
                "dimension": self.dimension,
                "model": self.model,
                "meta": self.meta,
                "prefix": self.prefix,
                "suffix": self.suffix,
                "meta_fields_to_embed": self.meta_fields_to_embed,
                "embedding_separator": self.embedding_separator,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MockDocumentEmbedder":
        return cls(**data.get("init_parameters", {}))

    def warm_up(self) -> None:
        return None

    def _prepare_text_to_embed(self, document: Document) -> str:
        meta_values = [str(document.meta.get(field, "")) for field in self.meta_fields_to_embed]
        if document.content:
            meta_values.append(document.content)
        return self.prefix + self.embedding_separator.join(meta_values) + self.suffix

    def _embed(self, text: str) -> list[float]:
        if self.embedding is not None:
            return list(self.embedding)
        if self.embedding_fn is not None:
            return _coerce_embedding(self.embedding_fn(text), name="the embedding_fn output")
        return _deterministic_embedding(text, self.dimension)

    @component.output_types(documents=list[Document], meta=dict[str, Any])
    def run(self, documents: list[Document]) -> dict[str, Any]:
        texts_to_embed: list[str] = []
        new_documents: list[Document] = []
        for doc in documents:
            text = self._prepare_text_to_embed(doc)
            texts_to_embed.append(text)
            new_documents.append(replace_document(doc, embedding=self._embed(text)))
        meta: dict[str, Any] = {"model": self.model, "usage": _estimate_usage(texts_to_embed)}
        if self.meta:
            meta.update(self.meta)
        return {"documents": new_documents, "meta": meta}


@component
class MockTextEmbedder:
    """确定性文本嵌入器（用于查询向量）。"""

    def __init__(
        self,
        embedding: list[float] | None = None,
        embedding_fn: EmbeddingFn | None = None,
        dimension: int = 768,
        model: str = "mock-model",
        meta: dict[str, Any] | None = None,
        prefix: str = "",
        suffix: str = "",
    ) -> None:
        if embedding is not None and embedding_fn is not None:
            raise ValueError("Only one of 'embedding' or 'embedding_fn' can be set.")
        if embedding is None and embedding_fn is None and dimension <= 0:
            raise ValueError("'dimension' must be a positive integer.")
        self.embedding = _coerce_embedding(embedding, name="'embedding'") if embedding is not None else None
        self.embedding_fn = embedding_fn
        self.dimension = dimension
        self.model = model
        self.meta = meta
        self.prefix = prefix
        self.suffix = suffix

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.embedders.MockTextEmbedder",
            "init_parameters": {
                "dimension": self.dimension,
                "model": self.model,
                "meta": self.meta,
                "prefix": self.prefix,
                "suffix": self.suffix,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MockTextEmbedder":
        return cls(**data.get("init_parameters", {}))

    def _embed(self, text: str) -> list[float]:
        if self.embedding is not None:
            return list(self.embedding)
        if self.embedding_fn is not None:
            return _coerce_embedding(self.embedding_fn(text), name="the embedding_fn output")
        return _deterministic_embedding(text, self.dimension)

    @component.output_types(embedding=list[float], meta=dict[str, Any])
    def run(self, text: str) -> dict[str, Any]:
        if not isinstance(text, str):
            raise TypeError("MockTextEmbedder expects a string as input.")
        text_to_embed = self.prefix + text + self.suffix
        meta: dict[str, Any] = {"model": self.model, "usage": _estimate_usage([text_to_embed])}
        if self.meta:
            meta.update(self.meta)
        return {"embedding": self._embed(text_to_embed), "meta": meta}