# -*- coding: utf-8 -*-
"""第 4 章 归并与建图：名称规范化、描述合并、度数与社区标签。

演示机制
--------
1. ``merge.normalize_name``：NFKC / 全角转半角 / 空白折叠 / 小写；同名跨文档归并；
2. ``merge.merge_description``：句子级去重 + 超长按长度截断；
3. ``merge.merge_entities`` / ``merge.merge_relations``：跨两篇文档同一实体 / 同一关系
   键合并，描述、关键词、来源片段列表归并；
4. 归并产物写入 ``graph.GraphStorage``，打印节点 / 边统计、度数与确定性社区标签。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 归并阶段：``lightrag/operate.py`` 名称规范化、描述拼接去重、关系按端点归并；
- 图存储后端：``lightrag/kg/networkx_impl.py``（NetworkXStorage），可换 Neo4j / Memgraph；
- 社区标签：真实侧节点带社区属性；mini ``community_label`` 由名称哈希分桶模拟，
  不是真实社区检测。

口径说明：mini 无别名表 / 同义词聚类，规范化后同名即合并；source_id 保留首次出现
片段（超限默认 KEEP 口径，真实侧上限 200）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import GraphStorage, community_label
from mini_lightrag.merge import (
    merge_description,
    merge_entities,
    merge_relations,
    normalize_name,
)

ENTITY_RECORDS = [
    {"name": "星舟物流", "type": "organization", "description": "区域物流企业，总部设在南山", "source_id": "chk-0001"},
    {"name": " 星舟物流 ", "type": "organization", "description": "开通华南冷链专线", "source_id": "chk-0002"},
    {"name": "自动分拣线", "type": "system", "description": "部署在南山分拨中心", "source_id": "chk-0001"},
]

RELATION_RECORDS = [
    {"src": "星舟物流", "tgt": "华南冷链专线", "keywords": ["开通"],
     "description": "星舟物流开通华南冷链专线", "source_id": "chk-0002"},
    {"src": "星舟物流", "tgt": "华南冷链专线", "keywords": ["线路"],
     "description": "连接广州与深圳", "source_id": "chk-0002"},
    {"src": "星舟物流", "tgt": "自动分拣线", "keywords": ["提供", "设备"],
     "description": "星舟物流提供自动分拣线", "source_id": "chk-0001"},
]


def main() -> None:
    print(S.section("4.1 名称规范化：全角 / 大小写 / 空白"))
    for raw in ["  星舟物流  ", "ＳＴＡＲ 舟物流", "Auto  Sorting Line", "  自动分拣线\t"]:
        print(S.kv(repr(raw), normalize_name(raw)))

    print(S.section("4.2 描述合并：句子去重与截断"))
    merged_desc = merge_description("星舟物流运营南山分拨中心。", "星舟物流运营南山分拨中心。南山分拨中心部署自动分拣线。")
    print(S.kv("merged_description", merged_desc))
    print(S.kv("merged_length", len(merged_desc)))
    truncated = merge_description("x" * 300, "y" * 300, max_len=120)
    print(S.kv("truncated_length", len(truncated)))
    print(S.kv("truncated_tail", truncated[-12:]))

    print(S.section("4.3 跨文档实体归并（同一规范化名）"))
    merged_nodes = merge_entities(ENTITY_RECORDS)
    for name, node in sorted(merged_nodes.items()):
        print(S.kv(name, {
            "type": node.type,
            "description": node.description,
            "source_id": node.source_id,
            "description_length": len(node.description),
        }))

    print(S.section("4.4 跨文档关系归并（同一关系键）"))
    merged_edges = merge_relations(RELATION_RECORDS)
    for key, rel in sorted(merged_edges.items()):
        print(S.kv(key, {
            "src": rel.src, "tgt": rel.tgt,
            "keywords": rel.keywords, "description": rel.description,
            "source_id": rel.source_id, "weight": round(rel.weight, 6),
        }))

    print(S.section("4.5 写入 GraphStorage：度数与社区标签"))
    graph = GraphStorage()
    for node in merged_nodes.values():
        graph.upsert_node(node)
    for rel in merged_edges.values():
        graph.upsert_edge(rel)
    print(S.kv("graph_stats", graph.stats()))
    print(S.kv("degrees", graph.edge_degrees()))
    for name in sorted(graph.nodes):
        print(S.kv(f"community:{name}", community_label(name)))
    print(S.kv("determinism", {
        "label_first": community_label("星舟物流"),
        "label_normalized": community_label(normalize_name("  星舟物流 ")),
    }))


if __name__ == "__main__":
    main()
