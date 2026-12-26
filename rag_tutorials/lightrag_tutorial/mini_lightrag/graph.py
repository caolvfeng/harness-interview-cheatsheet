"""内存图存储（教学镜像）。

真实源码锚点
------------
- 真实 LightRAG 的图存储在 ``lightrag/kg/``：``NetworkXStorage``（内存 NetworkX）、
  ``Neo4JStorage``、``Neo4jRelaxed``、``MemgraphStorage`` 等，节点 / 边带
  描述、关键词、权重与社区标签；社区划分真实侧走 Leiden / 社区检测。

mini 简化点
-----------
- 图用两个字典（节点表 / 边表）承载，不依赖 NetworkX；社区标签由名称哈希
  确定性分桶模拟，不跑真实社区检测；所有遍历结果先排序，保证快照可复现。
"""

from __future__ import annotations

import hashlib
from typing import Dict, List, Optional, Tuple

from .types import EntityNode, Relation


def community_label(name: str, buckets: int = 16) -> str:
    """由实体名哈希派生确定性社区标签 ``c-<bucket>``。

    对应真实侧 KG 节点的社区属性；mini 不做社区检测，只做稳定分桶，
    便于讲义观察“同桶实体”现象。
    """
    digest = hashlib.sha256(name.encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) % buckets
    return f"c-{bucket:02d}"


class GraphStorage:
    """字典实现的有向图：节点表 + 边表。

    机制：``upsert_node`` 合并节点画像；``upsert_edge`` 写入边并同步两端度数；
    ``neighbors`` 返回一跳邻居（按名称排序）；``stats`` 给出节点 / 边计数。
    """

    def __init__(self) -> None:
        self.nodes: Dict[str, EntityNode] = {}
        self.edges: Dict[str, Relation] = {}

    def upsert_node(self, node: EntityNode) -> None:
        """写入或合并节点；同名保留更长描述。"""
        existing = self.nodes.get(node.name)
        if existing is None:
            if not node.community:
                node.community = community_label(node.name)
            self.nodes[node.name] = node
        else:
            existing.description = (
                existing.description
                if len(existing.description) >= len(node.description)
                else node.description
            )
            existing.type = existing.type or node.type
            existing.source_id = existing.source_id or node.source_id

    def upsert_edge(self, rel: Relation) -> None:
        """写入或合并边；同步起点 / 终点度数。"""
        from .merge import normalize_relation_key

        key = normalize_relation_key(rel.src, rel.tgt)
        if key in self.edges:
            old = self.edges[key]
            old.description = old.description if len(old.description) >= len(rel.description) else rel.description
            old.keywords = sorted(set(old.keywords) | set(rel.keywords))
            old.weight = max(old.weight, rel.weight)
        else:
            self.edges[key] = rel
        for endpoint in (rel.src, rel.tgt):
            if endpoint in self.nodes:
                self.nodes[endpoint].degree = self._degree_of(endpoint)
            else:
                self.nodes[endpoint] = EntityNode(
                    name=endpoint, community=community_label(endpoint)
                )

    def get_node(self, name: str) -> Optional[EntityNode]:
        """按规范化名取节点；未命中返回 ``None``。"""
        from .merge import normalize_name

        return self.nodes.get(normalize_name(name))

    def get_edge(self, src: str, tgt: str) -> Optional[Relation]:
        """按端点取边；未命中返回 ``None``。"""
        from .merge import normalize_relation_key

        return self.edges.get(normalize_relation_key(src, tgt))

    def neighbors(self, node: str, k: int = 1) -> List[str]:
        """返回一跳邻居名称列表（排序）；``k`` 预留多跳扩展，mini 固定一跳。"""
        from .merge import normalize_name

        target = normalize_name(node)
        if k < 1:
            return []
        result: List[str] = []
        for key, rel in self.edges.items():
            if rel.src == target:
                result.append(rel.tgt)
            elif rel.tgt == target:
                result.append(rel.src)
        return sorted(set(result))

    def edge_degrees(self) -> Dict[str, int]:
        """返回每个节点的度数（关联边数），键排序。"""
        degrees: Dict[str, int] = {name: 0 for name in self.nodes}
        for rel in self.edges.values():
            degrees[rel.src] = degrees.get(rel.src, 0) + 1
            degrees[rel.tgt] = degrees.get(rel.tgt, 0) + 1
        return dict(sorted(degrees.items()))

    def _degree_of(self, node: str) -> int:
        return self.edge_degrees().get(node, 0)

    def delete_node(self, name: str) -> None:
        """删除节点及其关联边（删除一致性清理用）。"""
        from .merge import normalize_name

        target = normalize_name(name)
        self.nodes.pop(target, None)
        stale = [
            key
            for key, rel in self.edges.items()
            if rel.src == target or rel.tgt == target
        ]
        for key in stale:
            self.edges.pop(key, None)

    def delete_edge(self, src: str, tgt: str) -> None:
        """删除指定边并同步度数。"""
        from .merge import normalize_name, normalize_relation_key

        self.edges.pop(normalize_relation_key(src, tgt), None)
        for endpoint in (normalize_name(src), normalize_name(tgt)):
            if endpoint in self.nodes:
                self.nodes[endpoint].degree = self._degree_of(endpoint)

    def remove_source_edges(self, source_id: str) -> List[str]:
        """删除来源片段为 ``source_id`` 的边，返回被删边键列表（排序）。"""
        stale = [
            key for key, rel in self.edges.items() if rel.source_id == source_id
        ]
        for key in sorted(stale):
            self.edges.pop(key, None)
        return sorted(stale)

    def stats(self) -> Dict[str, int]:
        """图统计快照：节点数、边数、含描述节点数。"""
        described = sum(1 for n in self.nodes.values() if n.description)
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "described_nodes": described,
        }
