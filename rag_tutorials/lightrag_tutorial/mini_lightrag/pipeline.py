"""端到端编排引擎：分块 → 抽取 → 归并 → 建图 → 画像 → 向量 → 查询 / 删除。

真实源码锚点
------------
- 真实 LightRAG 主流程在 ``lightrag/lightrag.py``（``ainsert`` / ``insert``）与
  ``lightrag/operate.py``：文档分块、LLM 抽取、归并建图、KV 画像、向量写入、
  状态流转；删除走 ``adelete_by_doc_id``，需要四类存储一致性清理。

mini 简化点
-----------
- 全同步、单线程：无 ``asyncio`` 并发；存储全在内存；删除按“来源片段”判定
  残留，保证删除后图 / KV / 向量计数回到插入前基线。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from .chunker import ChunkConfig, chunk_document
from .config import Config
from .docstatus import DocStatusStorage
from .embedding import HashEmbedding
from .errors import ConflictError, NotFoundError, StorageError
from .extract import extract_entities_relations
from .graph import GraphStorage
from .kv import CACHE_KIND_ENTITY, CACHE_KIND_RELATION, KVStorage, LLMCache
from .llm import RoleLLM
from .merge import merge_entities, merge_relations, normalize_relation_key
from .observability import Metrics
from .query import run_query
from .types import (
    Chunk,
    DocStatus,
    IngestStats,
    QueryParam,
    QueryResult,
)
from .vectorstore import VectorStorage


def create_engine(
    config: Optional[Config] = None,
    llm: Optional[RoleLLM] = None,
    embedding: Optional[HashEmbedding] = None,
) -> LightRAGEngine:
    """引擎工厂：按可选配置构造 ``LightRAGEngine``（教学便利函数）。"""
    return LightRAGEngine(config=config, llm=llm, embedding=embedding)


class LightRAGEngine:
    """mini_lightrag 编排引擎。

    口径说明（重复文档）：``insert`` 对已存在的 ``doc_id`` 抛 ``ConflictError``，
    不做静默 upsert；如需重写，先 ``delete_doc`` 再插入。对应真实侧去重 /
    upsert 分支中的“拒绝冲突”口径。
    """

    def __init__(
        self,
        config: Optional[Config] = None,
        llm: Optional[RoleLLM] = None,
        embedding: Optional[HashEmbedding] = None,
        metrics: Optional[Metrics] = None,
    ) -> None:
        self.config: Config = config or Config()
        self.llm: RoleLLM = llm or RoleLLM()
        self.embedding: HashEmbedding = embedding or HashEmbedding()
        self.metrics: Metrics = metrics or Metrics()

        self.graph = GraphStorage()
        self.vector = VectorStorage(self.embedding)
        self.entity_kv = KVStorage(CACHE_KIND_ENTITY)
        self.relation_kv = KVStorage(CACHE_KIND_RELATION)
        self.chunk_kv = KVStorage("chunk")
        self.docstatus = DocStatusStorage()
        self.llm_cache = LLMCache()

        self._doc_seq: int = 0
        self._chunk_seq: int = 0

    # ------------------------------------------------------------------
    # 写入链路
    # ------------------------------------------------------------------

    def insert(self, docs: Sequence[Any]) -> IngestStats:
        """批量导入文档。

        输入每条可为 ``(doc_id, text)`` 元组，或 ``{"doc_id": ..., "text": ...}``
        字典；缺省 doc_id 自动分配 ``doc-N``。重复 doc_id 抛 ``ConflictError``。
        """
        stats = IngestStats()
        for raw in docs:
            doc_id, text = self._normalize_doc(raw)
            self._ensure_not_duplicate(doc_id)
            self._ingest_one(doc_id, text, stats)
        return stats

    def _normalize_doc(self, raw: Any) -> Tuple[str, str]:
        if isinstance(raw, dict):
            return str(raw.get("doc_id") or ""), str(raw.get("text", ""))
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            return str(raw[0]), str(raw[1])
        raise StorageError("storage backend failure: unsupported document shape")

    def _ensure_not_duplicate(self, doc_id: str) -> None:
        try:
            self.docstatus.get_status(doc_id)
        except NotFoundError:
            return
        raise ConflictError(f"document already exists: {doc_id}")

    def _ingest_one(self, doc_id: str, text: str, stats: IngestStats) -> None:
        self._doc_seq += 1
        if not doc_id:
            doc_id = f"doc-{self._doc_seq}"
        self.docstatus.set_status(doc_id, DocStatus.PENDING)
        self.metrics.incr("documents_pending")

        # 状态推进到 processing 后执行分块与抽取。
        try:
            self.docstatus.set_status(doc_id, DocStatus.PROCESSING)
            chunks = self._chunk(doc_id, text)
            entities, relations = extract_entities_relations(
                chunks, self.llm, gleaning=self.config.gleaning
            )
            self._build_graph(entities, relations)
            self._write_profiles(chunks)
            self.docstatus.set_status(doc_id, DocStatus.PROCESSED)
            stats.documents += 1
            stats.chunks += len(chunks)
            stats.entities = len(self.graph.nodes)
            stats.relations = len(self.graph.edges)
            self.metrics.incr("documents_processed")
        except Exception as exc:  # noqa: BLE001 - 状态落 failed 后上抛
            self.docstatus.set_status(doc_id, DocStatus.FAILED, error=str(exc))
            stats.errors += 1
            raise

    def _chunk(self, doc_id: str, text: str) -> List[Chunk]:
        cfg = ChunkConfig(
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
        )
        chunks = chunk_document(text, strategy=self.config.chunk_strategy, config=cfg)
        for chunk in chunks:
            self._chunk_seq += 1
            chunk.id = f"chk-{self._chunk_seq:04d}"
            chunk.doc_id = doc_id
            self.chunk_kv.upsert(
                [chunk.id],
                [{"id": chunk.id, "doc_id": doc_id, "content": chunk.content, "tokens": chunk.tokens}],
            )
            self.vector.upsert(
                chunk.id,
                chunk.content,
                "chunk",
                payload={"doc_id": doc_id, "tokens": chunk.tokens},
            )
        return chunks

    def _build_graph(self, entities: List[Dict[str, Any]], relations: List[Dict[str, Any]]) -> None:
        merged_nodes = merge_entities(entities)
        # 归并后的节点写入图；边归并后写入图并同步度数。
        merged_edges = merge_relations(relations)
        for node in merged_nodes.values():
            self.graph.upsert_node(node)
        for rel in merged_edges.values():
            self.graph.upsert_edge(rel)
        degrees = self.graph.edge_degrees()
        for name, degree in degrees.items():
            if name in self.graph.nodes:
                self.graph.nodes[name].degree = degree

    def _write_profiles(self, chunks: List[Chunk]) -> None:
        """把实体 / 关系画像写入 KV 与向量库（实体名、关系键作为向量 id）。"""
        entity_keys: List[str] = []
        entity_values: List[Dict[str, Any]] = []
        for name, node in self.graph.nodes.items():
            entity_keys.append(name)
            entity_values.append(
                {
                    "name": name,
                    "type": node.type,
                    "description": node.description,
                    "source_id": node.source_id,
                    "degree": node.degree,
                    "community": node.community,
                }
            )
            self.vector.upsert(
                name,
                f"{node.name} {node.description}",
                "entity",
                payload={"type": node.type, "community": node.community},
            )
        self.entity_kv.upsert(entity_keys, entity_values)

        rel_keys: List[str] = []
        rel_values: List[Dict[str, Any]] = []
        for key, rel in self.graph.edges.items():
            rel_keys.append(key)
            rel_values.append(
                {
                    "src": rel.src,
                    "tgt": rel.tgt,
                    "keywords": rel.keywords,
                    "description": rel.description,
                    "weight": rel.weight,
                    "source_id": rel.source_id,
                }
            )
            self.vector.upsert(
                key,
                f"{rel.src} {rel.tgt} {' '.join(rel.keywords)} {rel.description}",
                "relation",
                payload={"keywords": rel.keywords},
            )
        self.relation_kv.upsert(rel_keys, rel_values)

    # ------------------------------------------------------------------
    # 删除链路
    # ------------------------------------------------------------------

    def delete_doc(self, doc_id: str) -> Dict[str, int]:
        """删除文档并清理四类存储：chunk 向量、文档状态、画像 KV、图节点 / 边。

        清理口径：
        1. 删除属于该文档的 chunk 向量与 chunk KV；
        2. 删除来源片段属于被删 chunk 的关系边；
        3. 删除失去全部关联边、且来源片段属于被删 chunk 的实体节点；
        4. 同步清理对应实体 / 关系画像 KV 与向量；
        5. 删除文档状态记录。
        被其他文档仍引用的实体 / 关系保留。
        """
        self.docstatus.get_status(doc_id)  # 不存在抛 NotFoundError

        chunk_records = [
            record
            for record in self.chunk_kv.all().values()
            if record.get("doc_id") == doc_id
        ]
        deleted_chunk_ids = sorted(record["id"] for record in chunk_records)
        deleted_set = set(deleted_chunk_ids)

        # 1) chunk 向量与 KV
        self.vector.delete(deleted_chunk_ids)
        for cid in deleted_chunk_ids:
            self.chunk_kv.delete(cid)

        # 2) 关系边清理
        stale_rel_keys = sorted(
            key
            for key, rel in self.graph.edges.items()
            if rel.source_id in deleted_set
        )
        removed_relations: List[Tuple[str, str, str]] = []
        for key in stale_rel_keys:
            rel = self.graph.edges.pop(key)
            removed_relations.append((rel.src, rel.tgt, key))
            self.relation_kv.delete(key)
            self.vector.delete([key])

        # 3) 实体节点清理：失去全部邻居，且其来源片段已被删除或已不存在于 chunk KV。
        #    规则用「来源片段是否仍存活」而不是「本次是否被删」，保证跨文档共享实体
        #    （首个来源片段先删、后续来源片段后删）在所有引用片段都消失后也能被回收。
        remaining_chunks = set(self.chunk_kv.keys())
        removed_entities: List[str] = []
        for name in sorted(self.graph.nodes):
            node = self.graph.nodes[name]
            if self.graph.neighbors(name, k=1):
                continue
            if node.source_id in deleted_set or node.source_id not in remaining_chunks:
                self.graph.nodes.pop(name, None)
                removed_entities.append(name)
                self.entity_kv.delete(name)
                self.vector.delete([name])

        # 度数回写
        for name, degree in self.graph.edge_degrees().items():
            if name in self.graph.nodes:
                self.graph.nodes[name].degree = degree

        # 5) 状态记录
        self.docstatus.delete(doc_id)
        self.metrics.incr("documents_deleted")

        return {
            "deleted_chunks": len(deleted_chunk_ids),
            "deleted_relations": len(removed_relations),
            "deleted_entities": len(removed_entities),
        }

    # ------------------------------------------------------------------
    # 查询与统计
    # ------------------------------------------------------------------

    def query(self, question: str, param: Optional[QueryParam] = None) -> QueryResult:
        """查询入口，委托 ``query.run_query``（对应真实侧 ``insert`` 后的 ``query``）。"""
        return run_query(self, question, param)

    def astats(self) -> Dict[str, Any]:
        """全库统计快照（确定性键排序）。"""
        return {
            "documents": self.docstatus.count(),
            "chunks": self.chunk_kv.count(),
            "entities": len(self.graph.nodes),
            "relations": len(self.graph.edges),
            "entity_kv": self.entity_kv.count(),
            "relation_kv": self.relation_kv.count(),
            "vectors": self.vector.count(),
            "graph": self.graph.stats(),
            "docstatus": self.docstatus.summary(),
            "llm_cache": self.llm_cache.snapshot(),
        }
