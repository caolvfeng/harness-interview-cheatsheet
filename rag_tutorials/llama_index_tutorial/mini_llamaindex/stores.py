"""stores.py —— RAG 组成 4（文档/索引存储）与 5（向量存储）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/storage/docstore/simple_docstore.py  —— SimpleDocumentStore
- llama_index/core/storage/docstore/types.py           —— BaseDocumentStore 契约
- llama_index/core/storage/index_store/simple_index_store.py —— SimpleIndexStore
- llama_index/core/storage/index_store/types.py        —— BaseIndexStore 契约
- llama_index/core/vector_stores/simple.py            —— SimpleVectorStore
- llama_index/core/vector_stores/types.py              —— MetadataFilter / MetadataFilters
- llama_index/core/storage/storage_context.py         —— StorageContext

mini 版简化：
- 真实 docstore/index_store/vector_store 都基于可插拔 KVStore（fsspec / Redis / Mongo…），
  mini 版全部用进程内 dict + JSON 落盘，去掉 fsspec、命名空间与图存储；
- 真实向量存储把 metadata 与 ref_doc_id 存在独立字典里，mini 版沿用同一字典结构；
- 过滤条件只支持文档级 metadata 过滤，不做 schema/向量维度的过滤表达式。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from .embeddings import cosine_similarity
from .schema import BaseNode, NodeWithScore


# ───────────────────────────── 元数据过滤 ─────────────────────────────


class FilterOperator(str, Enum):
    """元数据比较运算符（对齐 vector_stores/types.py 的 FilterOperator）。"""

    EQ = "=="
    NE = "!="
    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    IN = "in"
    NIN = "nin"
    CONTAINS = "contains"


@dataclass
class MetadataFilter:
    """单条 metadata 过滤条件。"""

    key: str
    value: Any
    operator: FilterOperator = FilterOperator.EQ


@dataclass
class MetadataFilters:
    """过滤条件组合；condition 为 "and" / "or"。filters 可嵌套 MetadataFilters。"""

    filters: list[MetadataFilter | "MetadataFilters"]
    condition: str = "and"


def _coerce_number(value: Any) -> Optional[float]:
    """尽量把值转成数字；转不动返回 None（非数字比较按 False 处理）。"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _match_one(metadata: dict[str, Any], flt: MetadataFilter) -> bool:
    """判断单条 filter 是否命中；缺字段一律 False（含 IN/NIN）。"""
    if flt.key not in metadata:
        return False
    meta_value = metadata[flt.key]
    op = flt.operator
    if op == FilterOperator.EQ:
        return meta_value == flt.value
    if op == FilterOperator.NE:
        return meta_value != flt.value
    if op in (FilterOperator.GT, FilterOperator.GTE, FilterOperator.LT, FilterOperator.LTE):
        a, b = _coerce_number(meta_value), _coerce_number(flt.value)
        if a is None or b is None:
            return False
        if op == FilterOperator.GT:
            return a > b
        if op == FilterOperator.GTE:
            return a >= b
        if op == FilterOperator.LT:
            return a < b
        return a <= b
    if op == FilterOperator.IN:
        return meta_value in flt.value
    if op == FilterOperator.NIN:
        return meta_value not in flt.value
    if op == FilterOperator.CONTAINS:
        return str(flt.value) in str(meta_value)
    return False


def _matches(node: "BaseNode | dict[str, Any] | None", filters: Optional[MetadataFilters]) -> bool:
    """按 condition 合并过滤；node 可为 BaseNode 或裸 metadata dict。

    缺字段时该条 filter 视为 False；filters 为 None 直接放行。
    """
    if filters is None:
        return True
    metadata = node.metadata if isinstance(node, BaseNode) else (node or {})
    results: list[bool] = []
    for flt in filters.filters:
        if isinstance(flt, MetadataFilters):
            results.append(_matches(metadata, flt))
        else:
            results.append(_match_one(metadata, flt))
    if filters.condition == "or":
        return any(results)
    return all(results)


# ───────────────────────────── 进程内 KVStore ─────────────────────────────


class SimpleKVStore:
    """最简单的键值存储：dict 内存 + JSON 持久化。

    对应真实：llama_index/core/storage/kvstore/simple_kvstore.py。
    """

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        self._data: dict[str, Any] = dict(data or {})

    def put(self, key: str, value: Any) -> None:
        self._data[key] = value

    def get(self, key: str) -> Any:
        return self._data.get(key)

    def get_all(self) -> dict[str, Any]:
        return dict(self._data)

    def delete(self, key: str) -> None:
        self._data.pop(key, None)

    # ── 序列化 ──
    def to_dict(self) -> dict[str, Any]:
        return {"data": self._data}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SimpleKVStore":
        return cls(data=dict(d.get("data", {})))

    def persist(self, path: str | os.PathLike) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def from_persist_path(cls, path: str | os.PathLike) -> "SimpleKVStore":
        p = Path(path)
        if not p.is_file():
            return cls()
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))


# ───────────────────────────── 文档（节点）库 ─────────────────────────────


class SimpleDocumentStore:
    """节点库：node_id -> node；ref_doc_id -> {node_id,...}。

    对应真实：llama_index/core/storage/docstore/simple_docstore.py。
    注意：这里的 ``docs`` 存的是被切分后的 TextNode（真实同名实现亦如此）。
    """

    def __init__(self) -> None:
        self.docs: dict[str, BaseNode] = {}
        self.ref_doc_info: dict[str, set[str]] = {}
        # 内容哈希登记表：node_id / doc_id -> 内容 hash（对齐真实 docstore 的
        # ``{"doc_hash": node.hash}`` 元数据；真实里在 keyval_docstore.add_documents 里写入）。
        self.doc_hashes: dict[str, str] = {}

    def add_documents(self, docs: list[BaseNode], allow_update: bool = False) -> None:
        for node in docs:
            if node.node_id in self.docs and not allow_update:
                continue
            self.docs[node.node_id] = node
            self.doc_hashes.setdefault(node.node_id, node.hash())
            if node.source_node is not None:
                ref_id = node.source_node.node_id
                self.ref_doc_info.setdefault(ref_id, set()).add(node.node_id)

    def get_node(self, node_id: str) -> Optional[BaseNode]:
        return self.docs.get(node_id)

    def get_document(self, doc_id: str) -> Optional[BaseNode]:
        return self.docs.get(doc_id)

    def document_exists(self, doc_id_or_hash: str) -> bool:
        return (
            doc_id_or_hash in self.docs
            or doc_id_or_hash in self.ref_doc_info
            or doc_id_or_hash in self.doc_hashes.values()
        )

    # ── 文档内容哈希（对齐真实 BaseDocumentStore 的同名方法）──
    def set_document_hash(self, doc_id: str, doc_hash: str) -> None:
        self.doc_hashes[doc_id] = doc_hash

    def set_document_hashes(self, doc_hashes: dict[str, str]) -> None:
        self.doc_hashes.update(doc_hashes)

    def get_document_hash(self, doc_id: str) -> Optional[str]:
        return self.doc_hashes.get(doc_id)

    def get_all_document_hashes(self) -> dict[str, str]:
        """返回 {内容 hash: 登记 id}（真实同名方法口径：doc_hash -> doc_id）。"""
        return {h: doc_id for doc_id, h in self.doc_hashes.items()}

    def delete_document(self, doc_id: str, raise_error: bool = True) -> None:
        if doc_id in self.ref_doc_info:
            node_ids = list(self.ref_doc_info.pop(doc_id))
            for node_id in node_ids:
                self.docs.pop(node_id, None)
                self.doc_hashes.pop(node_id, None)
            self.doc_hashes.pop(doc_id, None)
        elif doc_id in self.docs:
            self.docs.pop(doc_id, None)
            self.doc_hashes.pop(doc_id, None)
        elif raise_error:
            raise KeyError(f"document {doc_id!r} not found")

    def delete_node(self, node_id: str) -> None:
        self.docs.pop(node_id, None)
        self.doc_hashes.pop(node_id, None)

    # ── 序列化 ──
    def to_dict(self) -> dict[str, Any]:
        return {
            "docs": {nid: node.to_dict() for nid, node in self.docs.items()},
            "ref_doc_info": {rid: list(nids) for rid, nids in self.ref_doc_info.items()},
            "doc_hashes": dict(self.doc_hashes),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SimpleDocumentStore":
        store = cls()
        for nid, node_dict in d.get("docs", {}).items():
            store.docs[nid] = BaseNode.from_dict(node_dict)
        for rid, nids in d.get("ref_doc_info", {}).items():
            store.ref_doc_info[rid] = set(nids)
        store.doc_hashes = dict(d.get("doc_hashes", {}))
        return store

    def persist(self, path: str | os.PathLike) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def from_persist_path(cls, path: str | os.PathLike) -> "SimpleDocumentStore":
        p = Path(path)
        if not p.is_file():
            return cls()
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))


# ───────────────────────────── 索引结构库 ─────────────────────────────


class SimpleIndexStore:
    """索引结构库：index_id -> IndexDict（索引结构）。

    对应真实：llama_index/core/storage/index_store/simple_index_store.py。
    """

    def __init__(self, index_structs: dict[str, Any] | None = None) -> None:
        self._index_structs: dict[str, Any] = dict(index_structs or {})

    def add_index_struct(self, index_struct: Any) -> None:
        self._index_structs[index_struct.index_id] = index_struct

    def get_index_struct(self, index_id: str) -> Optional[Any]:
        return self._index_structs.get(index_id)

    def index_structs(self) -> list[Any]:
        return list(self._index_structs.values())

    def delete_index_struct(self, index_id: str) -> None:
        self._index_structs.pop(index_id, None)

    # ── 序列化 ──
    def to_dict(self) -> dict[str, Any]:
        return {"index_structs": {nid: st.to_dict() for nid, st in self._index_structs.items()}}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SimpleIndexStore":
        # 延迟导入避免循环依赖：IndexDict 由 indices.py 提供
        from .indices import IndexDict

        store = cls()
        for nid, st in d.get("index_structs", {}).items():
            store._index_structs[nid] = IndexDict.from_dict(st)
        return store

    def persist(self, path: str | os.PathLike) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def from_persist_path(cls, path: str | os.PathLike) -> "SimpleIndexStore":
        p = Path(path)
        if not p.is_file():
            return cls()
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))


# ───────────────────────────── 向量存储 ─────────────────────────────


class SimpleVectorStore:
    """内存向量库：余弦相似度 + metadata 过滤。

    对应真实：llama_index/core/vector_stores/simple.py（SimpleVectorStore）。
    data 结构对齐真实实现：
        embedding_dict:        node_id -> 向量
        text_id_to_ref_doc_id: node_id -> ref_doc_id
        metadata_dict:        node_id -> metadata
        text:                 node_id -> 节点文本
    """

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        self.data: dict[str, Any] = data or {
            "embedding_dict": {},
            "text_id_to_ref_doc_id": {},
            "metadata_dict": {},
            "text": {},
        }

    def add(self, nodes: list[BaseNode], embeddings: list[list[float]]) -> None:
        for node, embedding in zip(nodes, embeddings):
            self.data["embedding_dict"][node.node_id] = list(embedding)
            self.data["text_id_to_ref_doc_id"][node.node_id] = node.ref_doc_id
            self.data["metadata_dict"][node.node_id] = dict(node.metadata)
            self.data["text"][node.node_id] = node.text

    def delete(self, node_id: str) -> None:
        for key in ("embedding_dict", "text_id_to_ref_doc_id", "metadata_dict", "text"):
            self.data[key].pop(node_id, None)

    def delete_nodes(self, node_ids: list[str]) -> None:
        for node_id in node_ids:
            self.delete(node_id)

    def query(
        self,
        query_embedding: list[float],
        similarity_top_k: int = 2,
        filters: Optional[MetadataFilters] = None,
        node_ids: Optional[set[str]] = None,
    ) -> list[NodeWithScore]:
        from .schema import TextNode

        scored: list[NodeWithScore] = []
        for node_id, embedding in self.data["embedding_dict"].items():
            if node_ids is not None and node_id not in node_ids:
                continue
            metadata = self.data["metadata_dict"].get(node_id, {})
            if not _matches(metadata, filters):
                continue
            score = cosine_similarity(query_embedding, embedding)
            scored.append(
                NodeWithScore(
                    node=TextNode(
                        node_id=node_id,
                        text=self.data["text"].get(node_id, ""),
                        metadata=dict(metadata),
                    ),
                    score=round(score, 4),
                )
            )
        # 分数降序；并列按 node_id 升序，保证结果确定性
        scored.sort(key=lambda nws: (-nws.score if nws.score is not None else 0.0, nws.node.node_id))
        return scored[:similarity_top_k]

    # ── 序列化 ──
    def to_dict(self) -> dict[str, Any]:
        return {"data": self.data}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SimpleVectorStore":
        return cls(data=dict(d.get("data", {})))

    def persist(self, path: str | os.PathLike) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def from_persist_path(cls, path: str | os.PathLike) -> "SimpleVectorStore":
        p = Path(path)
        if not p.is_file():
            return cls()
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))


# ───────────────────────────── 存储上下文 ─────────────────────────────


class StorageContext:
    """聚合 docstore / index_store / vector_store / kvstore 的上下文容器。

    对应真实：llama_index/core/storage/storage_context.py。
    mini 版简化：真实实现额外有 graph_store / property_graph_store / 多命名空间向量库，
    mini 版只保留四类存储，落盘为四个 JSON 文件。
    """

    def __init__(
        self,
        docstore: Optional[SimpleDocumentStore] = None,
        index_store: Optional[SimpleIndexStore] = None,
        vector_store: Optional[SimpleVectorStore] = None,
        kvstore: Optional[SimpleKVStore] = None,
    ) -> None:
        self.docstore = docstore or SimpleDocumentStore()
        self.index_store = index_store or SimpleIndexStore()
        self.vector_store = vector_store or SimpleVectorStore()
        self.kvstore = kvstore or SimpleKVStore()

    @classmethod
    def from_defaults(
        cls,
        docstore: Optional[SimpleDocumentStore] = None,
        index_store: Optional[SimpleIndexStore] = None,
        vector_store: Optional[SimpleVectorStore] = None,
        kvstore: Optional[SimpleKVStore] = None,
        persist_dir: str | os.PathLike | None = None,
    ) -> "StorageContext":
        if persist_dir is not None:
            return cls.from_persist_dir(persist_dir)
        return cls(
            docstore=docstore,
            index_store=index_store,
            vector_store=vector_store,
            kvstore=kvstore,
        )

    def persist(self, persist_dir: str | os.PathLike) -> None:
        d = Path(persist_dir)
        d.mkdir(parents=True, exist_ok=True)
        self.docstore.persist(d / "docstore.json")
        self.index_store.persist(d / "index_store.json")
        self.vector_store.persist(d / "vector_store.json")
        self.kvstore.persist(d / "kvstore.json")

    @classmethod
    def from_persist_dir(cls, persist_dir: str | os.PathLike) -> "StorageContext":
        d = Path(persist_dir)
        return cls(
            docstore=SimpleDocumentStore.from_persist_path(d / "docstore.json"),
            index_store=SimpleIndexStore.from_persist_path(d / "index_store.json"),
            vector_store=SimpleVectorStore.from_persist_path(d / "vector_store.json"),
            kvstore=SimpleKVStore.from_persist_path(d / "kvstore.json"),
        )
