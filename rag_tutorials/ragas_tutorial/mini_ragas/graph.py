"""知识图谱模型：Node / Relationship / KnowledgeGraph（测试集合成输入）。

真实侧 ``src/ragas/testset/graph.py``：Node.type 默认 UNKNOWN=""、properties={}，
Relationship 默认 bidirectional=False。mini 用内存字典承载，无 networkx / 事务，
save/load 走 JSON；节点主键为 title（同标题合并属性），关系默认单向。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence


class NodeType(Enum):
    """节点类型枚举（对应真实侧 ``graph.py`` 的 NodeType）。"""

    UNKNOWN = ""
    DOCUMENT = "document"
    CHUNK = "chunk"
    ENTITY = "entity"
    RELATION = "relation"


@dataclass
class Node:
    """图谱节点：标题 + 类型 + 属性表 + 嵌入向量。"""

    title: str
    type: NodeType = NodeType.UNKNOWN
    properties: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None

    @property
    def summary(self) -> str:
        """节点摘要：标题拼接属性值（真实侧 Node.summary 拼 title+properties）。"""
        parts = [self.title]
        for _, value in sorted(self.properties.items()):
            parts.append(" ".join(str(v) for v in value) if isinstance(value, list) else str(value))
        return " ".join(part for part in parts if part)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典。"""
        return {
            "title": self.title,
            "type": self.type.value,
            "properties": dict(self.properties),
            "embedding": list(self.embedding) if self.embedding else None,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "Node":
        """从字典还原节点。"""
        return cls(
            title=str(raw["title"]),
            type=NodeType(raw.get("type", "")),
            properties=dict(raw.get("properties", {})),
            embedding=raw.get("embedding"),
        )


@dataclass
class Relationship:
    """图谱边：源节点 → 目标节点 + 属性 + 相似度。"""

    source: str
    target: str
    properties: Dict[str, Any] = field(default_factory=dict)
    similarity: float = 1.0
    bidirectional: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典。"""
        return {
            "source": self.source,
            "target": self.target,
            "properties": dict(self.properties),
            "similarity": self.similarity,
            "bidirectional": self.bidirectional,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "Relationship":
        """从字典还原关系。"""
        return cls(
            source=str(raw["source"]),
            target=str(raw["target"]),
            properties=dict(raw.get("properties", {})),
            similarity=float(raw.get("similarity", 1.0)),
            bidirectional=bool(raw.get("bidirectional", False)),
        )


class KnowledgeGraph:
    """内存知识图谱：节点表 + 边表，供合成器抽取实体 / 主题生成查询。

    内部为 ``_nodes`` / ``_relationships``，对外用 ``nodes()`` /
    ``relationships()`` 暴露有序列表（避免属性与方法同名遮蔽）。
    """

    def __init__(self) -> None:
        self._nodes: Dict[str, Node] = {}
        self._relationships: List[Relationship] = []

    def add_node(self, node: Node) -> Node:
        """加入节点；同标题合并属性（已存在节点补全新属性键）。"""
        existing = self._nodes.get(node.title)
        if existing is None:
            self._nodes[node.title] = node
            return node
        for key, value in node.properties.items():
            existing.properties.setdefault(key, value)
        if node.embedding is not None:
            existing.embedding = node.embedding
        return existing

    def add_edge(self, relationship: Relationship) -> Relationship:
        """加入关系；端点节点不存在时自动补 UNKNOWN 节点。"""
        if relationship.source not in self._nodes:
            self.add_node(Node(title=relationship.source))
        if relationship.target not in self._nodes:
            self.add_node(Node(title=relationship.target))
        self._relationships.append(relationship)
        return relationship

    def get_node(self, title: str) -> Optional[Node]:
        """按标题取节点；不存在返回 ``None``。"""
        return self._nodes.get(title)

    def neighbors(self, title: str) -> List[Node]:
        """取一跳邻居节点（单向 / 双向关系均纳入）。"""
        seen: Dict[str, Node] = {}
        for rel in self._relationships:
            if rel.source == title and rel.target in self._nodes:
                seen.setdefault(rel.target, self._nodes[rel.target])
            if rel.target == title and rel.source in self._nodes:
                seen.setdefault(rel.source, self._nodes[rel.source])
            if rel.bidirectional:
                if rel.target == title and rel.source in self._nodes:
                    seen.setdefault(rel.source, self._nodes[rel.source])
                if rel.source == title and rel.target in self._nodes:
                    seen.setdefault(rel.target, self._nodes[rel.target])
        return list(seen.values())

    def nodes(self) -> List[Node]:
        """全部节点列表（按标题排序，确定性输出）。"""
        return [self._nodes[key] for key in sorted(self._nodes)]

    def edges(self) -> List[Relationship]:
        """全部关系列表（``relationships`` 别名）。"""
        return list(self._relationships)

    def relationships(self) -> List[Relationship]:
        """全部关系列表。"""
        return list(self._relationships)

    @classmethod
    def from_documents(cls, documents: Sequence[Dict[str, Any]]) -> "KnowledgeGraph":
        """从文档字典列表建图：文档节点 + 实体节点连边。"""
        graph = cls()
        for doc in documents:
            doc_id = str(doc.get("doc_id") or doc.get("title") or "doc")
            graph.add_node(Node(
                title=doc_id,
                type=NodeType.DOCUMENT,
                properties={
                    "text": str(doc.get("text", "")),
                    "entities": list(doc.get("entities", [])),
                    "themes": list(doc.get("themes", [])),
                },
            ))
            for entity in doc.get("entities", []):
                graph.add_node(Node(title=str(entity), type=NodeType.ENTITY))
                graph.add_edge(Relationship(source=doc_id, target=str(entity)))
        return graph

    def save(self, path: str) -> None:
        """图谱落盘为 JSON（节点表 + 边表）。"""
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = {
            "nodes": [n.to_dict() for n in self.nodes()],
            "relationships": [r.to_dict() for r in self.relationships()],
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "KnowledgeGraph":
        """从 JSON 文件读回图谱。"""
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        graph = cls()
        for raw in payload.get("nodes", []):
            graph.add_node(Node.from_dict(raw))
        for raw in payload.get("relationships", []):
            graph.add_edge(Relationship.from_dict(raw))
        return graph

    def __len__(self) -> int:
        return len(self._nodes)

    def __repr__(self) -> str:  # pragma: no cover
        return f"KnowledgeGraph(n_nodes={len(self._nodes)}, n_relationships={len(self._relationships)})"
