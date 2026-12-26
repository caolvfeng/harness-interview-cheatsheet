# -*- coding: utf-8 -*-
"""demo_05_knowledge_graph —— 第 5 章：Node / Relationship / KnowledgeGraph 模型。

展示什么
--------
1. 由 4 篇虚构文档建图：节点数 / 类型分布 / 关系数，按标题取节点与一跳邻居；
2. ``Node.summary`` 派生属性、``NodeType.UNKNOWN`` 空串口径、``Relationship.bidirectional`` 默认 False；
3. 手动追加 CHUNK 节点，``save`` / ``load`` JSON 往返后节点数相等。

对应讲义：第二篇 第 5 章「知识图谱模型：Node / Relationship / KnowledgeGraph」。
真实锚点：``src/ragas/testset/graph.py``（NodeType L17-L32、Node L35-L52、
Relationship L92-L118、KnowledgeGraph L145-L204）；mini 镜像：``mini_ragas/graph.py``。
"""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import fresh_dir, kv, make_graph, section  # noqa: E402
from mini_ragas import KnowledgeGraph, Node, NodeType, Relationship  # noqa: E402


def main() -> None:
    print("demo_05_knowledge_graph — 文档 / 实体节点、关系与图谱 JSON 往返")

    print(section("5.1 由 4 篇虚构文档建图"))
    kg = make_graph()
    type_counts = Counter(node.type.value for node in kg.nodes())
    print(kv("n_nodes", len(kg)))
    print(kv("n_relationships", len(kg.relationships())))
    print(kv("node_type_counts", dict(sorted(type_counts.items()))))
    print(kv("node_titles", sorted(n.title for n in kg.nodes())))

    print(section("5.2 节点探查：按标题取节点与一跳邻居"))
    target = kg.get_node("冷藏车厢")
    print(kv("node_title", target.title))
    print(kv("node_type", target.type.value))
    print(kv("node_property_keys", sorted(target.properties.keys())))
    print(kv("neighbors", sorted(n.title for n in kg.neighbors("冷藏车厢"))))
    print(kv("node_summary", target.summary))

    print(section("5.3 节点 / 关系默认口径"))
    unknown = Node(title="anonymous")
    print(kv("unknown_type_value", unknown.type.value))
    print(kv("unknown_type_is_empty", unknown.type.value == NodeType.UNKNOWN.value))
    rel = Relationship(source="doc-b", target="冷藏车厢")
    print(kv("relationship_bidirectional_default", rel.bidirectional))
    chunk = Node(title="chunk-1", type=NodeType.CHUNK, properties={"text": "分拣线相关片段"})
    kg.add_node(chunk)
    print(kv("after_add_node", len(kg)))
    print(kv("chunk_type", kg.get_node("chunk-1").type.value))

    print(section("5.4 save / load JSON 往返"))
    work = fresh_dir("demo_05")
    json_path = work / "kg.json"
    kg.save(str(json_path))
    loaded = KnowledgeGraph.load(str(json_path))
    print(kv("file_name", json_path.name))
    print(kv("len_equal", len(loaded) == len(kg)))
    print(kv("loaded_titles", sorted(n.title for n in loaded.nodes())))

    print(section("结论"))
    print("- 图谱节点主键为 title；文档节点 type=document，实体节点 type=entity，同标题节点合并属性。")
    print("- Node.summary 由标题拼接属性值得到；NodeType.UNKNOWN 取值为空串；Relationship 默认单向。")
    print("- save/load 走 JSON 落盘，节点表 + 边表可在评测与合成链路之间复用。")


if __name__ == "__main__":
    main()
