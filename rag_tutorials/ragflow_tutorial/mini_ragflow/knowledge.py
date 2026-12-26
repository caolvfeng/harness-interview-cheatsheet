# -*- coding: utf-8 -*-
"""mini_ragflow.knowledge —— 知识编译：实体关系图、层级摘要树、文档级摘要。

真实侧 GraphRAG 在 `internal/agentic_rag` / `internal/rag`（实体关系抽取、社区聚类、
local/global search），RAPTOR 在摄取管线的层级摘要编译；mini 用规则抽取 + 确定性聚类
复刻图索引与摘要树的数据结构和检索语义。
"""
import re
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

from .embedding import tokenize
from .entities import Chunk

ENTITY_LEXICON: tuple[str, ...] = (
    "线束",
    "铜价",
    "铝合金",
    "BOM",
    "域控制器",
    "碳酸锂",
    "供应商",
    "良率",
    "报价",
    "包装",
    "物流",
    "成本预测",
    "压接",
    "端子",
)

_RELATION_VERBS = ("上涨", "包括", "导致", "是", "用于", "依赖", "匹配")
_CLAUSE_RE = re.compile(r"(.+?)(上涨|包括|导致|是|用于|依赖|匹配)(.+)")


def extract_entities(text: str, lexicon: Optional[Sequence[str]] = None) -> list[str]:
    """词典命中 + ``X是Y`` 句式主语；返回去重排序实体。"""
    words = list(lexicon or ENTITY_LEXICON)
    found: set[str] = set()
    for word in words:
        if word and word in text:
            found.add(word)
    for match in re.finditer(r"([一-鿿A-Za-z0-9]+?)是", text):
        subject = match.group(1).strip()
        if subject:
            found.add(subject)
    return sorted(found)


def extract_relations(text: str) -> list[tuple[str, str, str]]:
    """规则抽取 ``A 动词 B`` 三元组；返回排序去重结果。"""
    relations: set[tuple[str, str, str]] = set()
    for clause in re.split(r"[。；;\n]", text):
        match = _CLAUSE_RE.search(clause)
        if not match:
            continue
        src, rel, dst = match.group(1).strip(), match.group(2), match.group(3).strip()
        if src and dst and rel in _RELATION_VERBS:
            relations.add((src, rel, dst))
    return sorted(relations)


@dataclass
class KbCompile:
    """知识库编译产物：wiki 条目、图索引、摘要树与统计。"""

    wiki: list[dict[str, Any]]
    graph: "GraphIndex"
    tree: "SummaryTree"
    stats: dict[str, Any] = field(default_factory=dict)


class GraphIndex:
    """实体关系图：实体→分块映射、邻接表、关系三元组。"""

    def __init__(self) -> None:
        self._entity_chunks: dict[str, set[str]] = {}
        self._adj: dict[str, set[str]] = {}
        self._relations: list[tuple[str, str, str, str]] = []

    def add_entity(self, name: str, chunk_id: str) -> None:
        self._entity_chunks.setdefault(name, set()).add(chunk_id)
        self._adj.setdefault(name, set())

    def add_relation(self, src: str, rel: str, dst: str, chunk_id: str) -> None:
        self.add_entity(src, chunk_id)
        self.add_entity(dst, chunk_id)
        self._adj[src].add(dst)
        self._adj[dst].add(src)
        self._relations.append((src, rel, dst, chunk_id))

    def entities(self) -> list[str]:
        return sorted(self._entity_chunks)

    def relations(self) -> list[tuple[str, str, str, str]]:
        return sorted(self._relations)

    def neighbors(self, name: str, hops: int = 1) -> list[str]:
        seen: set[str] = set()
        frontier = {name}
        for _ in range(max(1, hops)):
            nxt: set[str] = set()
            for node in frontier:
                nxt.update(self._adj.get(node, set()))
            nxt -= seen
            seen.update(nxt)
            frontier = nxt
        seen.discard(name)
        return sorted(seen)

    def local_search(self, name: str, hops: int = 2) -> dict[str, Any]:
        neighbors = self.neighbors(name, hops=hops)
        chunks = set(self._entity_chunks.get(name, set()))
        for node in neighbors:
            chunks.update(self._entity_chunks.get(node, set()))
        return {
            "entity": name,
            "neighbors": neighbors,
            "chunks": sorted(chunks),
        }

    def global_search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        q_tokens = set(tokenize(query))
        communities: list[dict[str, Any]] = []
        for entity in self.entities():
            summary = "；".join(
                f"{src} {rel} {dst}"
                for src, rel, dst, _ in self._relations
                if src == entity or dst == entity
            ) or f"实体 {entity}"
            score = len(q_tokens & set(tokenize(entity + summary)))
            communities.append(
                {"community": entity, "summary": summary, "entities": [entity], "_score": score}
            )
        communities.sort(key=lambda c: (-c["_score"], c["community"]))
        for item in communities:
            item.pop("_score", None)
        return communities[:top_k]

    def stats(self) -> dict[str, Any]:
        return {
            "entities": len(self._entity_chunks),
            "relations": len(self._relations),
            "edges": sum(len(v) for v in self._adj.values()) // 2,
        }


class SummaryTree:
    """RAPTOR 层级摘要树：相邻节点聚类成父节点，逐层向上。"""

    def __init__(self) -> None:
        self.levels: list[list[dict[str, Any]]] = []

    def _summarize(self, texts: list[str], model: Any) -> str:
        joined = "\n".join(texts)
        if model is not None and hasattr(model, "chat"):
            reply = model.chat([{"role": "user", "content": f"请摘要以下内容:\n{joined}"}])
            return str(reply)
        first_sentences = [re.split(r"[。；\n]", t)[0] for t in texts if t.strip()]
        return " / ".join(first_sentences)

    def build(
        self,
        chunks: list[Chunk],
        cluster_size: int = 3,
        model: Any = None,
    ) -> "SummaryTree":
        level_zero: list[dict[str, Any]] = []
        for chunk in chunks:
            level_zero.append(
                {
                    "id": chunk.id,
                    "summary": chunk.content,
                    "sources": [chunk.id],
                    "children": [],
                }
            )
        self.levels = [level_zero]
        current = level_zero
        while len(current) > 1:
            parents: list[dict[str, Any]] = []
            for idx in range(0, len(current), cluster_size):
                group = current[idx:idx + cluster_size]
                summary = self._summarize([g["summary"] for g in group], model)
                sources = sorted({s for g in group for s in g["sources"]})
                parents.append(
                    {
                        "id": f"node-l{len(self.levels)}-{idx // cluster_size:04d}",
                        "summary": summary,
                        "sources": sources,
                        "children": [g["id"] for g in group],
                    }
                )
            self.levels.append(parents)
            current = parents
        return self

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        q_tokens = set(tokenize(query))
        hits: list[dict[str, Any]] = []
        for level_idx, level in enumerate(self.levels):
            for node in level:
                score = len(q_tokens & set(tokenize(node["summary"])))
                hits.append(
                    {
                        "level": level_idx,
                        "node": node["id"],
                        "sources": node["sources"],
                        "_score": score,
                    }
                )
        hits.sort(key=lambda h: (-h["_score"], h["node"]))
        for item in hits:
            item.pop("_score", None)
        return hits[:top_k]

    def stats(self) -> dict[str, Any]:
        return {
            "levels": len(self.levels),
            "nodes": [len(level) for level in self.levels],
        }


class KnowledgeCompiler:
    """知识编译入口：文档级摘要 + 知识库 wiki/图/树编译物。"""

    def __init__(self, model: Any = None) -> None:
        self.model = model

    def compile_document(self, parsed: Any, chunks: list[Chunk]) -> dict[str, Any]:
        if not chunks:
            return {"summary": "", "keywords": [], "doc_id": ""}
        doc_id = chunks[0].doc_id
        if self.model is not None and hasattr(self.model, "chat"):
            summary = str(self.model.chat([{"role": "user", "content": "请摘要本文档"}]))
        else:
            summary = chunks[0].content.split("\n")[0]
        keywords = extract_entities("\n".join(c.content for c in chunks))
        return {"summary": summary, "keywords": keywords, "doc_id": doc_id}

    def compile(
        self,
        doc_compiles: list[dict[str, Any]],
        chunks: list[Chunk],
        kb_id: str,
    ) -> KbCompile:
        wiki: list[dict[str, Any]] = []
        graph = GraphIndex()
        for compile_info in doc_compiles:
            chunk_ids = [c.id for c in chunks if c.doc_id == compile_info.get("doc_id")]
            wiki.append(
                {
                    "title": compile_info.get("summary", "")[:20],
                    "content": compile_info.get("summary", ""),
                    "chunk_ids": chunk_ids,
                }
            )
        for chunk in chunks:
            for entity in extract_entities(chunk.content):
                graph.add_entity(entity, chunk.id)
            for src, rel, dst in extract_relations(chunk.content):
                graph.add_relation(src, rel, dst, chunk.id)
        tree = SummaryTree().build(chunks, model=self.model)
        stats = {
            "kb_id": kb_id,
            "wiki_entries": len(wiki),
            "graph": graph.stats(),
            "tree": tree.stats(),
        }
        return KbCompile(wiki=wiki, graph=graph, tree=tree, stats=stats)
