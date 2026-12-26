"""组成 2 · 摄取管线（去重 / 缓存 / 三库写入）。

对应真实源码：
- ``llama-index-core/llama_index/core/ingestion/pipeline.py``（``DocstoreStrategy`` /
  ``IngestionPipeline``）；
- ``llama-index-core/llama_index/core/ingestion/cache.py``（``IngestionCache``）。

mini 版说明：
- 真实管线按「逐 transformation 的内容哈希」缓存，并有多进程 / 持久化 / 警告回退等轨道；
  本模块按 mini 契约：按文档整体缓存一条记录，docstore 去重键为 ``doc.hash()``。
- 真实 ``UPSERTS`` 会比对哈希，变了才删旧重建；mini 契约把 ``UPDATE`` 独立成策略，
  ``UPSERTS`` 遇到已存在文档直接跳过（已处理过）。
- 本模块不直接依赖 stores/indices 实现；docstore / vector_store 按鸭子类型调用。
"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from .embeddings import BaseEmbedding
from .schema import Document, TextNode


class DocstoreStrategy(str, Enum):
    """文档去重策略（真实：``ingestion/pipeline.py`` 同名枚举）。"""

    UPSERTS = "upserts"
    DUPLICATES_ONLY = "duplicates_only"
    UPDATE = "update"


class IngestionCache:
    """内存级摄取缓存：键 ``f"{transform_name}:{doc_hash}"``（真实：底层 SimpleKVStore）。"""

    def __init__(self, nodes: Optional[dict] = None) -> None:
        self._data: dict[str, list[TextNode]] = dict(nodes or {})
        self._hits = 0
        self._misses = 0

    @property
    def hits(self) -> int:
        return self._hits

    @property
    def misses(self) -> int:
        return self._misses

    def get(self, key: str) -> Optional[list[TextNode]]:
        if key in self._data:
            self._hits += 1
            return list(self._data[key])
        self._misses += 1
        return None

    def put(self, key: str, nodes: list[TextNode]) -> None:
        self._data[key] = list(nodes)


class IngestionPipeline:
    """文档摄取管线：去重 → 缓存 → 顺次 transformations → 写 docstore / vector_store。"""

    def __init__(
        self,
        transformations: list,
        cache: Optional[IngestionCache] = None,
        docstore: object = None,
        vector_store: object = None,
        embed_model: Optional[BaseEmbedding] = None,
        docstore_strategy: DocstoreStrategy = DocstoreStrategy.UPSERTS,
    ) -> None:
        self.transformations = list(transformations)
        self.cache = cache if cache is not None else IngestionCache()
        self.docstore = docstore
        self.vector_store = vector_store
        self.embed_model = embed_model
        self.docstore_strategy = docstore_strategy
        self.last_report: dict = {}

    def _cache_key(self, doc_hash: str) -> str:
        transform_name = "+".join(type(t).__name__ for t in self.transformations) or "default"
        return f"{transform_name}:{doc_hash}"

    def run(
        self,
        documents: list[Document],
        show_progress: bool = False,
    ) -> list[TextNode]:
        """顺次处理文档，返回本次产出的节点列表。"""
        report = {
            "documents": len(documents),
            "cache_hits": 0,
            "duplicates_skipped": 0,
            "nodes_out": 0,
        }
        out: list[TextNode] = []

        for doc in documents:
            doc_hash = doc.hash()
            doc_id = getattr(doc, "doc_id", None) or doc.node_id

            # 1) docstore 去重（对齐真实 ingestion/pipeline.py 的 _handle_duplicates / _handle_upserts）：
            #    - UPSERTS / DUPLICATES_ONLY：docstore 里已有同内容哈希 → 跳过（duplicates_skipped += 1）
            #    - UPDATE：按 doc_id 查旧哈希；有旧记录先删旧节点（docstore + vector_store）再重算
            if self.docstore is not None:
                if self.docstore_strategy == DocstoreStrategy.UPDATE:
                    # 先按 doc_id 找旧记录；找不到（Document 每次实例化换 id）再按内容哈希找
                    # 上一次由管线登记、且带子节点的文档记录
                    old_doc_id = None
                    if self.docstore.get_document_hash(doc_id) is not None:
                        old_doc_id = doc_id
                    else:
                        for k, h in self.docstore.doc_hashes.items():
                            if h == doc_hash and k in self.docstore.ref_doc_info:
                                old_doc_id = k
                                break
                    if old_doc_id is not None:
                        old_ids = set(self.docstore.ref_doc_info.get(old_doc_id, set()))
                        if old_doc_id in self.docstore.docs:
                            old_ids.add(old_doc_id)
                        self.docstore.delete_document(old_doc_id, raise_error=False)
                        if self.vector_store is not None and hasattr(self.vector_store, "delete_nodes") and old_ids:
                            self.vector_store.delete_nodes(sorted(old_ids))
                elif doc_hash in self.docstore.get_all_document_hashes():
                    report["duplicates_skipped"] += 1
                    continue

            # 2) 缓存：命中则不重跑 transformations
            cache_key = self._cache_key(doc_hash)
            cached = self.cache.get(cache_key)
            if cached is not None:
                nodes = cached
                report["cache_hits"] += 1
            else:
                nodes: list[Document | TextNode] = [doc]
                for transformation in self.transformations:
                    nodes = transformation.transform(nodes)
                self.cache.put(cache_key, nodes)

            # 3) 写 docstore（节点库 node_id → node；血缘 ref_doc_id 由 docstore 侧登记），
            #    并把「文档 → 内容哈希」登记进去，供下次去重按哈希命中
            if self.docstore is not None:
                self.docstore.add_documents(nodes)
                self.docstore.set_document_hash(doc_id, doc_hash)

            # 4) 有向量库且有 embedding 模型时，向量化并写入向量库
            if self.vector_store is not None and self.embed_model is not None:
                embeddings = [
                    self.embed_model.get_text_embedding(node.get_content("embed"))
                    for node in nodes
                ]
                self.vector_store.add(nodes, embeddings)

            out.extend(nodes)

        report["nodes_out"] = len(out)
        self.last_report = report
        return out
