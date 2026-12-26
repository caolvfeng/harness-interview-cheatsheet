"""mini_haystack/document_store.py —— InMemoryDocumentStore + 过滤器 DSL + BM25 + 向量检索。

对齐真实 haystack 3.6.0 的 ``haystack.document_stores.in_memory.InMemoryDocumentStore``：
- 文档字典 ``storage: dict[id -> Document]``；``write_documents`` 支持 DuplicatePolicy.FAIL/SKIP/OVERWRITE；
- BM25 统计量增量维护（freq_token / doc_len / avg_doc_len / freq_vocab_for_idf），默认算法 BM25L；
- ``embedding_retrieval``：``dot_product``（默认，scale 用 expit(score/100)）或 ``cosine``（scale 用 (score+1)/2）；
- 过滤器 DSL：比较条件 ``{"field","operator","value"}`` + 逻辑条件 ``{"operator":"AND/OR/NOT","conditions":[...]}``。

mini 的简化：
- 不加锁、不做跨实例共享索引（不做 ``shared``/``index`` 全局表）；用 ``shared=False`` 的实例内存储；
- 过滤器不解析 ISO 日期字符串（字符串按原样比较），不支持 ByteStream 过滤；
- BM25Plus 可省略（mini 实现 BM25L 与 BM25Okapi 两种，Plus 抛 ValueError）。
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable

from .datatypes import Document, replace_document
from .errors import DocumentStoreError, DuplicateDocumentError, FilterError
from .serialization import default_from_dict, default_to_dict

BM25_SCALING_FACTOR = 8
DOT_PRODUCT_SCALING_FACTOR = 100


def expit(x: float) -> float:
    """logistic sigmoid：把 BM25 原始分 / 点积原始分压到 0–1。"""
    return 1 / (1 + math.exp(-x))


class DuplicatePolicy(Enum):
    NONE = "none"
    SKIP = "skip"
    OVERWRITE = "overwrite"
    FAIL = "fail"


class FilterPolicy(Enum):
    REPLACE = "replace"
    MERGE = "merge"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(value: str) -> "FilterPolicy":
        mapping = {e.value.lower(): e for e in FilterPolicy}
        policy = mapping.get(value.lower() if value else "")
        if policy is None:
            raise ValueError(f"Unknown FilterPolicy type '{value}'. Supported types are: {list(mapping.keys())}")
        return policy


def apply_filter_policy(
    policy: FilterPolicy, init_filters: dict[str, Any] | None, runtime_filters: dict[str, Any] | None
) -> dict[str, Any] | None:
    """REPLACE：运行时过滤器覆盖初始化过滤器；MERGE：两套条件 AND 合并。

    注意：真实 haystack 3.6.0 的 ``FilterPolicy`` 是普通 ``Enum``（不是 str 枚举），retriever 的 ``__init__``
    原样保存参数、不做 ``from_str``。所以传字符串 ``"merge"`` 时 ``"merge" == FilterPolicy.MERGE`` 为 False，
    会静默退化成 REPLACE。这里保留同一行为（只认枚举成员），讲课与 demo_06 会专门演示这个坑。
    """
    if policy == FilterPolicy.MERGE and init_filters and runtime_filters:
        return {"operator": "AND", "conditions": [init_filters, runtime_filters]}
    return runtime_filters or init_filters


# ───────────────────────────── 过滤器 DSL ─────────────────────────────

_CJK_CHAR_CLASS = (
    r"\u1100-\u11ff\ua960-\ua97f\ud7b0-\ud7ff\u3130-\u318f\uac00-\ud7af"
    r"\u3041-\u3096\u30a1-\u30fa\u30fc\u31f0-\u31ff\u3400-\u4dbf"
    r"\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f\uffa0-\uffdc"
)
_WORD_CHAR = rf"[^\W{_CJK_CHAR_CLASS}]"
DEFAULT_BM25_TOKENIZATION_REGEX = rf"{_WORD_CHAR}+|[{_CJK_CHAR_CLASS}]"


def _equal(value: Any, filter_value: Any) -> bool:
    if isinstance(value, bool) != isinstance(filter_value, bool):
        return False
    return value == filter_value


def _in(value: Any, filter_value: Any) -> bool:
    if not isinstance(filter_value, list):
        raise FilterError(
            f"Filter value must be a `list` when using operator 'in' or 'not in', received type '{type(filter_value)}'"
        )
    return any(_equal(e, value) for e in filter_value)


COMPARISON_OPERATORS = {
    "==": lambda v, f: _equal(v, f),
    "!=": lambda v, f: not _equal(v, f),
    ">": lambda v, f: v is not None and f is not None and v > f,
    ">=": lambda v, f: v is not None and f is not None and v >= f,
    "<": lambda v, f: v is not None and f is not None and v < f,
    "<=": lambda v, f: v is not None and f is not None and v <= f,
    "in": _in,
    "not in": lambda v, f: not _in(v, f),
}
LOGICAL_OPERATORS = ("AND", "OR", "NOT")


def _get_field_value(document: Any, field_name: str) -> Any:
    if "." in field_name:
        parts = field_name.split(".")
        value = getattr(document, parts[0], None)
        for part in parts[1:]:
            if not isinstance(value, dict) or part not in value:
                return None
            value = value[part]
        return value
    if hasattr(document, field_name):
        return getattr(document, field_name)
    meta = getattr(document, "meta", {})
    return meta.get(field_name) if isinstance(meta, dict) else None


def _comparison_condition(condition: dict[str, Any], document: Any) -> bool:
    if "field" not in condition:
        return _logic_condition(condition, document)
    if "operator" not in condition:
        raise FilterError(f"'operator' key missing in {condition}")
    if "value" not in condition:
        raise FilterError(f"'value' key missing in {condition}")
    operator = condition["operator"]
    if operator not in COMPARISON_OPERATORS:
        raise FilterError(f"Unknown comparison operator '{operator}'. Valid operators are: {sorted(COMPARISON_OPERATORS)}")
    value = _get_field_value(document, condition["field"])
    return COMPARISON_OPERATORS[operator](value, condition["value"])


def _logic_condition(condition: dict[str, Any], document: Any) -> bool:
    if "operator" not in condition:
        raise FilterError(f"'operator' key missing in {condition}")
    if "conditions" not in condition:
        raise FilterError(f"'conditions' key missing in {condition}")
    operator = condition["operator"]
    if operator not in LOGICAL_OPERATORS:
        raise FilterError(f"Unknown logical operator '{operator}'. Valid operators are: {sorted(LOGICAL_OPERATORS)}")
    conditions = condition["conditions"]
    if operator == "AND":
        return all(_comparison_condition(c, document) for c in conditions)
    if operator == "OR":
        return any(_comparison_condition(c, document) for c in conditions)
    return not all(_comparison_condition(c, document) for c in conditions)


def document_matches_filter(filters: dict[str, Any], document: Any) -> bool:
    if "field" in filters:
        return _comparison_condition(filters, document)
    return _logic_condition(filters, document)


# ───────────────────────────── BM25 统计 ─────────────────────────────

@dataclass
class BM25DocumentStats:
    freq_token: dict[str, int]
    doc_len: int


class InMemoryDocumentStore:
    """纯 Python 内存文档库：全文（BM25L）+ 向量（dot/cosine）+ 元数据过滤。"""

    def __init__(
        self,
        bm25_tokenization_regex: str = DEFAULT_BM25_TOKENIZATION_REGEX,
        bm25_algorithm: str = "BM25L",
        bm25_parameters: dict[str, Any] | None = None,
        embedding_similarity_function: str = "dot_product",
        return_embedding: bool = True,
    ) -> None:
        self.bm25_tokenization_regex = bm25_tokenization_regex
        self.tokenizer = re.compile(bm25_tokenization_regex).findall
        if bm25_algorithm not in ("BM25L", "BM25Okapi"):
            raise ValueError(f"BM25 algorithm '{bm25_algorithm}' is not supported (mini supports BM25L and BM25Okapi).")
        if embedding_similarity_function not in ("dot_product", "cosine"):
            raise ValueError(f"Embedding similarity function '{embedding_similarity_function}' is not supported.")
        self.bm25_algorithm = bm25_algorithm
        self.bm25_parameters = bm25_parameters or {}
        self.embedding_similarity_function = embedding_similarity_function
        self.return_embedding = return_embedding
        self.storage: dict[str, Document] = {}
        self._bm25_attr: dict[str, BM25DocumentStats] = {}
        self._total_doc_len = 0
        self._freq_vocab_for_idf: Counter = Counter()

    # —— 序列化 ——
    def to_dict(self) -> dict[str, Any]:
        return default_to_dict(
            self,
            bm25_tokenization_regex=self.bm25_tokenization_regex,
            bm25_algorithm=self.bm25_algorithm,
            bm25_parameters=self.bm25_parameters,
            embedding_similarity_function=self.embedding_similarity_function,
            return_embedding=self.return_embedding,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InMemoryDocumentStore":
        return default_from_dict(cls, data)

    def save_to_disk(self, path: str) -> None:
        payload = {"documents": [d.to_dict(flatten=False) for d in self.storage.values()], "store": self.to_dict()}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, sort_keys=True, indent=2)

    @classmethod
    def load_from_disk(cls, path: str) -> "InMemoryDocumentStore":
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        store = cls.from_dict(payload["store"])
        store.write_documents([Document.from_dict(d) for d in payload["documents"]], policy=DuplicatePolicy.OVERWRITE)
        return store

    # —— 基础读写 ——
    def count_documents(self) -> int:
        return len(self.storage)

    def filter_documents(self, filters: dict[str, Any] | None = None) -> list[Document]:
        if filters:
            self._validate_filters(filters)
            docs = [d for d in self.storage.values() if document_matches_filter(filters, d)]
        else:
            docs = list(self.storage.values())
        if not self.return_embedding:
            docs = [replace_document(d, embedding=None) for d in docs]
        return docs

    @staticmethod
    def _validate_filters(filters: dict[str, Any] | None) -> None:
        if filters and "operator" not in filters and "conditions" not in filters and "field" not in filters:
            raise ValueError(
                "Invalid filter syntax. See https://docs.haystack.deepset.ai/docs/metadata-filtering for details."
            )

    def write_documents(self, documents: Iterable[Document], policy: DuplicatePolicy = DuplicatePolicy.NONE) -> int:
        if isinstance(documents, str) or any(not isinstance(d, Document) for d in documents):
            raise ValueError("Please provide a list of Documents.")
        documents = list(documents)
        if policy == DuplicatePolicy.NONE:
            policy = DuplicatePolicy.FAIL
        written = len(documents)
        for doc in documents:
            if policy != DuplicatePolicy.OVERWRITE and doc.id in self.storage:
                if policy == DuplicatePolicy.FAIL:
                    raise DuplicateDocumentError(f"ID '{doc.id}' already exists.")
                if policy == DuplicatePolicy.SKIP:
                    written -= 1
                    continue
            if doc.id in self.storage:
                self.delete_documents([doc.id])
            self.storage[doc.id] = doc
            if doc.content is None:
                continue
            tokens = self._tokenize_bm25(doc.content)
            self._bm25_attr[doc.id] = BM25DocumentStats(freq_token=dict(Counter(tokens)), doc_len=len(tokens))
            self._freq_vocab_for_idf.update(set(tokens))
            self._total_doc_len += len(tokens)
        return written

    def delete_documents(self, document_ids: list[str]) -> None:
        for doc_id in document_ids:
            if doc_id not in self.storage:
                continue
            del self.storage[doc_id]
            stats = self._bm25_attr.pop(doc_id, None)
            if stats is None:
                continue
            self._freq_vocab_for_idf.subtract(Counter(stats.freq_token.keys()))
            for token in stats.freq_token:
                if self._freq_vocab_for_idf[token] <= 0:
                    del self._freq_vocab_for_idf[token]
            self._total_doc_len -= stats.doc_len

    def delete_all_documents(self) -> None:
        self.storage = {}
        self._bm25_attr = {}
        self._total_doc_len = 0
        self._freq_vocab_for_idf = Counter()

    def delete_by_filter(self, filters: dict[str, Any]) -> int:
        ids = [d.id for d in self.filter_documents(filters)]
        self.delete_documents(ids)
        return len(ids)

    def update_by_filter(self, filters: dict[str, Any], meta: dict[str, Any]) -> int:
        matched = self.filter_documents(filters)
        for doc in matched:
            new_doc = replace_document(doc, meta={**doc.meta, **meta})
            self.write_documents([new_doc], policy=DuplicatePolicy.OVERWRITE)
        return len(matched)

    # —— BM25 ——
    def _tokenize_bm25(self, text: str) -> list[str]:
        text = unicodedata.normalize("NFC", text.lower())
        return self.tokenizer(text)

    @property
    def _avg_doc_len(self) -> float:
        n = len(self._bm25_attr)
        return self._total_doc_len / n if n else 0.0

    def _score_bm25l(self, query: str, documents: list[Document]) -> list[tuple[Document, float]]:
        k = self.bm25_parameters.get("k1", 1.5)
        b = self.bm25_parameters.get("b", 0.75)
        delta = self.bm25_parameters.get("delta", 0.5)
        avg_doc_len = self._avg_doc_len
        n_corpus = len(self._bm25_attr)
        idf = {}
        for tok in set(self._tokenize_bm25(query)):
            n = self._freq_vocab_for_idf.get(tok, 0)
            idf[tok] = math.log((n_corpus + 1.0) / (n + 0.5)) * int(n != 0)

        def tf(token: str, freq: dict[str, int], doc_len: int) -> float:
            f_t = freq.get(token, 0.0)
            if f_t == 0:
                return 0.0
            ctd = f_t / (1 - b + b * doc_len / avg_doc_len)
            return (1.0 + k) * (ctd + delta) / (k + ctd + delta)

        out = []
        for doc in documents:
            stats = self._bm25_attr[doc.id]
            score = 0.0
            for tok, idf_v in idf.items():
                score += idf_v * tf(tok, stats.freq_token, stats.doc_len)
            out.append((doc, score))
        return out

    def _score_bm25okapi(self, query: str, documents: list[Document]) -> list[tuple[Document, float]]:
        k = self.bm25_parameters.get("k1", 1.5)
        b = self.bm25_parameters.get("b", 0.75)
        epsilon = self.bm25_parameters.get("epsilon", 0.25)
        avg_doc_len = self._avg_doc_len
        n_docs = len(self._bm25_attr)
        idf_all = {}
        sum_idf = 0.0
        neg_tokens = []
        for tok, n in self._freq_vocab_for_idf.items():
            value = math.log((n_docs - n + 0.5) / (n + 0.5))
            idf_all[tok] = value
            sum_idf += value
            if value < 0:
                neg_tokens.append(tok)
        eps = epsilon * sum_idf / len(self._freq_vocab_for_idf) if self._freq_vocab_for_idf else 0.0
        for tok in neg_tokens:
            idf_all[tok] = eps
        idf = {tok: idf_all.get(tok, 0.0) for tok in set(self._tokenize_bm25(query))}
        out = []
        for doc in documents:
            stats = self._bm25_attr[doc.id]
            freq = stats.freq_token
            doc_len = stats.doc_len
            score = 0.0
            for tok, idf_v in idf.items():
                f_t = freq.get(tok, 0.0)
                freq_norm = f_t + k * (1 - b + b * doc_len / avg_doc_len)
                score += idf_v * (f_t * (1.0 + k) / freq_norm if freq_norm else 0.0)
            out.append((doc, score))
        return out

    def bm25_retrieval(
        self, query: str, filters: dict[str, Any] | None = None, top_k: int = 10, scale_score: bool = False
    ) -> list[Document]:
        if not query:
            raise ValueError("Query should be a non-empty string")
        if top_k < 0:
            raise ValueError(f"top_k must be greater than or equal to 0, but got {top_k}")
        content_filter = {"field": "content", "operator": "!=", "value": None}
        if filters:
            if "operator" not in filters and "field" not in filters:
                raise ValueError("Invalid filter syntax. See https://docs.haystack.deepset.ai/docs/metadata-filtering for details.")
            filters = {"operator": "AND", "conditions": [content_filter, filters]}
        else:
            filters = content_filter
        all_docs = self.filter_documents(filters=filters)
        if not all_docs:
            return []
        if self._avg_doc_len == 0:
            scored = [(doc, 0.0) for doc in all_docs]
        elif self.bm25_algorithm == "BM25L":
            scored = self._score_bm25l(query, all_docs)
        else:
            scored = self._score_bm25okapi(query, all_docs)
        results = sorted(scored, key=lambda x: x[1], reverse=True)[:top_k]
        drop_non_positive = self.bm25_algorithm != "BM25Okapi"
        out: list[Document] = []
        for doc, score in results:
            if drop_non_positive and score <= 0.0:
                continue
            if scale_score:
                score = expit(score / BM25_SCALING_FACTOR)
            fields = doc.to_dict()
            fields["score"] = score
            if not self.return_embedding:
                fields.pop("embedding", None)
            out.append(Document.from_dict(fields))
        return out

    # —— 向量检索 ——
    def embedding_retrieval(
        self,
        query_embedding: list[float],
        filters: dict[str, Any] | None = None,
        top_k: int = 10,
        scale_score: bool = False,
        return_embedding: bool | None = False,
    ) -> list[Document]:
        if len(query_embedding) == 0 or not isinstance(query_embedding[0], float):
            raise ValueError("query_embedding should be a non-empty list of floats.")
        if top_k < 0:
            raise ValueError(f"top_k must be greater than or equal to 0, but got {top_k}")
        if filters:
            self._validate_filters(filters)
            all_docs = [d for d in self.storage.values() if document_matches_filter(filters, d)]
        else:
            all_docs = list(self.storage.values())
        with_emb = [d for d in all_docs if d.embedding is not None]
        if not with_emb:
            return []
        scores = self._compute_similarity_scores(query_embedding, with_emb, scale_score)
        resolved_return = self.return_embedding if return_embedding is None else return_embedding
        ranked = sorted(zip(with_emb, scores), key=lambda x: x[1], reverse=True)[:top_k]
        out: list[Document] = []
        for doc, score in ranked:
            fields = doc.to_dict()
            fields["score"] = score
            if resolved_return is False:
                fields["embedding"] = None
            out.append(Document.from_dict(fields))
        return out

    def _compute_similarity_scores(
        self, embedding: list[float], documents: list[Document], scale_score: bool
    ) -> list[float]:
        dims = {len(d.embedding) for d in documents}  # type: ignore[arg-type]
        if len(dims) > 1:
            raise DocumentStoreError(
                "The embedding size of all Documents should be the same. "
                "Please make sure that the Documents have been embedded with the same model."
            )
        if dims and next(iter(dims)) != len(embedding):
            raise DocumentStoreError(
                "The embedding size of the query should be the same as the embedding size of the Documents. "
                "Please make sure that the query has been embedded with the same model as the Documents."
            )
        q = list(embedding)
        if self.embedding_similarity_function == "cosine":
            qn = math.sqrt(sum(x * x for x in q)) or 1.0
            q = [x / qn for x in q]
        scores: list[float] = []
        for doc in documents:
            d = list(doc.embedding)  # type: ignore[arg-type]
            if self.embedding_similarity_function == "cosine":
                dn = math.sqrt(sum(x * x for x in d)) or 1.0
                d = [x / dn for x in d]
            score = sum(a * b for a, b in zip(q, d))
            if scale_score:
                if self.embedding_similarity_function == "dot_product":
                    score = expit(score / DOT_PRODUCT_SCALING_FACTOR)
                else:
                    score = (score + 1) / 2
            scores.append(score)
        return scores