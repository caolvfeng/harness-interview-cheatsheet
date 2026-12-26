"""indices.py —— RAG 组成 4（索引层：向量索引 / 摘要索引 / 关键词表索引）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/indices/vector_store/base.py     —— VectorStoreIndex / IndexDict
- llama_index/core/indices/list/base.py            —— SummaryIndex（list 索引）
- llama_index/core/indices/list/retrievers.py      —— SummaryIndexRetriever
- llama_index/core/indices/keyword_table/base.py    —— KeywordTableIndex
- llama_index/core/indices/keyword_table/retrievers.py —— KeywordTableRetriever
- llama_index/core/indices/base.py                 —— BaseIndex 契约

mini 版简化：
- 真实索引支持增量插入、异步加载、结构化索引（SQL/JSON/Pandas/PropertyGraph）等，
  mini 版只保留内存构建 + 向量/摘要/关键词表三种结构；
- 关键词抽取 mini 版用「哈希词表 token + 停用词过滤」的朴素实现，真实版用 RAKE / LLM 抽取；
- IndexDict.nodes_dict 真实存 node_id（data_structs.py:203），mini 版直接存节点原文 node.text。
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from .llms import tokenize
from .retrievers import (
    KeywordTableRetriever,
    SummaryIndexRetriever,
    VectorIndexRetriever,
)
from .settings import Settings
from .stores import MetadataFilters, StorageContext
from .schema import Document, TextNode


# 极简停用词表（中英混排；mini 版简化：真实版调用 globals_helper.stopwords / NLTK 词表）
_STOPWORDS = {
    "的", "了", "和", "与", "及", "或", "在", "是", "把", "被", "对", "从",
    "向", "为", "以", "之", "其", "等", "一", "个", "上", "下", "中", "我",
    "你", "他", "她", "它", "我们", "你们", "他们", "the", "a", "an", "of",
    "and", "or", "to", "in", "is", "are", "for", "on",
}

_CJK = re.compile(r"[\u4e00-\u9fff]")


def _default_keyword_extract(text: str, max_keywords: int = 8) -> list[str]:
    """朴素关键词抽取：tokenize → 去停用词 → 去重保序，最多 max_keywords 个。

    mini 版简化：token 规则与 embedding 一致；英文/数字保留长度 >=2 的词，
    中文按字成 token（tokenizer 把每个汉字切为单 token），单字也保留以便中文检索命中。
    """
    seen: list[str] = []
    for tok in tokenize(text):
        if tok in _STOPWORDS:
            continue
        if not _CJK.search(tok) and len(tok) < 2:
            continue
        if tok not in seen:
            seen.append(tok)
        if len(seen) >= max_keywords:
            break
    return seen


@dataclass
class IndexDict:
    """索引结构（对应真实 indices/vector_store/base.py 的 IndexDict）。

    nodes_dict: node_id -> 节点文本；summary: 索引级摘要；
    table: 关键词表索引专用，keyword -> [node_id,...]。
    """

    index_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    nodes_dict: dict[str, str] = field(default_factory=dict)
    summary: Optional[str] = None
    table: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index_id": self.index_id,
            "nodes_dict": dict(self.nodes_dict),
            "summary": self.summary,
            "table": {k: list(v) for k, v in self.table.items()},
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "IndexDict":
        return cls(
            index_id=d.get("index_id") or str(uuid.uuid4()),
            nodes_dict=dict(d.get("nodes_dict", {})),
            summary=d.get("summary"),
            table={k: list(v) for k, v in d.get("table", {}).items()},
        )


class BaseIndex:
    """索引基类：持有索引结构与存储上下文。

    对应真实：llama_index/core/indices/base.py 的 BaseIndex。
    """

    def __init__(
        self,
        index_struct: IndexDict,
        storage_context: StorageContext,
        embed_model: Any = None,
        transformations: Optional[list[Any]] = None,
    ) -> None:
        self.index_struct = index_struct
        self.storage_context = storage_context
        self._embed_model = embed_model
        self._transformations = transformations

    @property
    def index_id(self) -> str:
        return self.index_struct.index_id

    @property
    def docstore(self):
        return self.storage_context.docstore

    @property
    def vector_store(self):
        return self.storage_context.vector_store

    @property
    def embed_model(self):
        return self._embed_model or Settings.resolve_embed_model()

    @property
    def transformations(self) -> list[Any]:
        return self._transformations or Settings.transformations or [Settings.resolve_node_parser()]


class VectorStoreIndex(BaseIndex):
    """向量索引：节点文本 → 哈希向量 → 余弦相似度检索。

    对应真实：llama_index/core/indices/vector_store/base.py。
    """

    def __init__(
        self,
        nodes: Optional[list[TextNode]] = None,
        storage_context: Optional[StorageContext] = None,
        embed_model: Any = None,
        transformations: Optional[list[Any]] = None,
        index_struct: Optional[IndexDict] = None,
        **kwargs: Any,
    ) -> None:
        """支持三种用法（对齐真实 VectorStoreIndex）：
        - ``VectorStoreIndex(nodes, storage_context=...)``：直接以已有节点建索引；
        - ``VectorStoreIndex.from_documents(docs, ...)``：先切分再建索引；
        - ``VectorStoreIndex(index_struct=..., storage_context=ctx)``：从持久化读回的
          ``IndexDict`` 重新挂载（真实侧对应 ``load_index_from_storage``）。
        """
        super().__init__(
            index_struct or IndexDict(),
            storage_context or StorageContext.from_defaults(),
            embed_model=embed_model,
            transformations=transformations,
        )
        if nodes:
            self._build_index_from_nodes(list(nodes))

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        storage_context: Optional[StorageContext] = None,
        embed_model: Any = None,
        transformations: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> "VectorStoreIndex":
        storage_context = storage_context or StorageContext.from_defaults()
        index = cls(None, storage_context, embed_model=embed_model,
                    transformations=transformations)
        cur_nodes: list[Any] = list(documents)
        for transform in index.transformations:
            cur_nodes = transform.transform(cur_nodes)
        index._build_index_from_nodes(cur_nodes)
        return index

    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        embeddings = self.embed_model.get_text_embedding_batch(
            [n.get_content("embed") for n in nodes]
        )
        self.vector_store.add(nodes, embeddings)
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct

    def insert(self, document: Document) -> None:
        cur_nodes = document
        for transform in self.transformations:
            cur_nodes = transform.transform([cur_nodes])
        self._build_index_from_nodes(cur_nodes)

    def insert_nodes(self, nodes: list[TextNode]) -> None:
        self._build_index_from_nodes(nodes)

    def delete_ref_doc(self, ref_doc_id: str, delete_from_docstore: bool = True) -> None:
        node_ids = list(self.docstore.ref_doc_info.get(ref_doc_id, set()))
        self.vector_store.delete_nodes(node_ids)
        if delete_from_docstore:
            self.docstore.delete_document(ref_doc_id, raise_error=False)
        for nid in node_ids:
            self.index_struct.nodes_dict.pop(nid, None)

    def refresh_ref_doc(self, document: Document) -> None:
        # mini 版简化：真实版会对比文档 hash 做增量更新，这里直接删旧插新
        doc_id = getattr(document, "doc_id", None) or document.node_id
        self.delete_ref_doc(doc_id, delete_from_docstore=True)
        self.insert(document)

    def as_retriever(
        self,
        similarity_top_k: int = 2,
        filters: Optional[MetadataFilters] = None,
        **kwargs: Any,
    ) -> VectorIndexRetriever:
        return VectorIndexRetriever(
            index=self,
            similarity_top_k=similarity_top_k,
            filters=filters,
            embed_model=self.embed_model,
            vector_store=self.vector_store,
        )

    def as_query_engine(
        self,
        similarity_top_k: int = 2,
        filters: Optional[MetadataFilters] = None,
        response_synthesizer: Any = None,
        node_postprocessors: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> Any:
        from .synthesize import RetrieverQueryEngine

        retriever = self.as_retriever(similarity_top_k=similarity_top_k, filters=filters)
        return RetrieverQueryEngine(
            retriever=retriever,
            response_synthesizer=response_synthesizer,
            node_postprocessors=node_postprocessors,
            filters=filters,
        )


class SummaryIndex(BaseIndex):
    """摘要/列表索引：不向量化，整库节点按顺序检索（SummaryIndexRetriever 返回全部节点）。

    对应真实：llama_index/core/indices/list/base.py（ListIndex）。
    """

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        storage_context: Optional[StorageContext] = None,
        transformations: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> "SummaryIndex":
        storage_context = storage_context or StorageContext.from_defaults()
        index = cls(IndexDict(), storage_context, transformations=transformations)
        cur_nodes: list[Any] = list(documents)
        for transform in index.transformations:
            cur_nodes = transform.transform(cur_nodes)
        index._build_index_from_nodes(cur_nodes)
        return index

    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct

    def as_retriever(self, filters: Optional[MetadataFilters] = None, **kwargs: Any) -> SummaryIndexRetriever:
        return SummaryIndexRetriever(index=self, filters=filters)

    def as_query_engine(
        self,
        response_synthesizer: Any = None,
        node_postprocessors: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> Any:
        from .synthesize import RetrieverQueryEngine, get_response_synthesizer

        retriever = self.as_retriever()
        # 真实 BaseIndex.as_query_engine → RetrieverQueryEngine.from_args，缺省 response_mode=COMPACT
        if response_synthesizer is None:
            response_synthesizer = get_response_synthesizer(
                "compact", llm=Settings.resolve_llm()
            )
        return RetrieverQueryEngine(
            retriever=retriever,
            response_synthesizer=response_synthesizer,
            node_postprocessors=node_postprocessors,
        )


class KeywordTableIndex(BaseIndex):
    """关键词表索引：节点 → 关键词 → 节点 id 倒排表。

    对应真实：llama_index/core/indices/keyword_table/base.py。
    """

    def __init__(
        self,
        index_struct: IndexDict,
        storage_context: StorageContext,
        embed_model: Any = None,
        transformations: Optional[list[Any]] = None,
        keyword_extract_fn: Any = None,
    ) -> None:
        super().__init__(index_struct, storage_context, embed_model=embed_model,
                         transformations=transformations)
        self._keyword_extract_fn = keyword_extract_fn or _default_keyword_extract

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        storage_context: Optional[StorageContext] = None,
        transformations: Optional[list[Any]] = None,
        keyword_extract_fn: Any = None,
        **kwargs: Any,
    ) -> "KeywordTableIndex":
        storage_context = storage_context or StorageContext.from_defaults()
        index = cls(
            IndexDict(),
            storage_context,
            transformations=transformations,
            keyword_extract_fn=keyword_extract_fn,
        )
        cur_nodes: list[Any] = list(documents)
        for transform in index.transformations:
            cur_nodes = transform.transform(cur_nodes)
        index._build_index_from_nodes(cur_nodes)
        return index

    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        table: dict[str, list[str]] = {}
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
            for kw in self._keyword_extract_fn(node.text):
                table.setdefault(kw, [])
                if node.node_id not in table[kw]:
                    table[kw].append(node.node_id)
        self.index_struct.table = table
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct

    def as_retriever(self, keyword_extract_fn: Any = None, **kwargs: Any) -> KeywordTableRetriever:
        return KeywordTableRetriever(index=self, keyword_extract_fn=keyword_extract_fn)

    def as_query_engine(
        self,
        response_synthesizer: Any = None,
        node_postprocessors: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> Any:
        from .synthesize import RetrieverQueryEngine

        retriever = self.as_retriever()
        return RetrieverQueryEngine(
            retriever=retriever,
            response_synthesizer=response_synthesizer,
            node_postprocessors=node_postprocessors,
        )
