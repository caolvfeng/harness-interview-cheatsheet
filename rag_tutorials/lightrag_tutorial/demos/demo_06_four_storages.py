# -*- coding: utf-8 -*-
"""第 6 章 四类存储：KV 画像、向量、图、文档状态的写读一致与删除清理。

演示机制
--------
1. 四类存储各自独立写 → 读 → 删，打印操作前后条数；
2. 引擎插入基线后删一篇文档，``astats`` 前后对比；
3. 对照真实侧默认四后端名称（本地零依赖实现，不是生产数据库组合）。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- KV 画像后端：``lightrag/kg/json_kv_impl.py`` 等；
- 向量后端：``lightrag/kg/`` 各 VectorStorage 实现；
- 图后端：``lightrag/kg/networkx_impl.py`` 等；
- 文档状态后端：``lightrag/kg/json_doc_status_impl.py`` 等；
- 默认组合：``lightrag/lightrag.py`` L890-L899。

口径说明：mini 四类存储全部在内存；删除按来源片段归属判定残留，被其他文档引用的
实体 / 关系保留（见第 7 章增量删除案例）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import (
    DocStatus,
    DocStatusStorage,
    EntityNode,
    GraphStorage,
    KVStorage,
    Relation,
    VectorStorage,
)


def main() -> None:
    print(S.section("6.1 KV 画像存储：写 → 读 → 删"))
    kv = KVStorage("entity")
    kv.upsert(["ent-001"], [{"name": "测试实体", "description": "演示画像"}])
    print(S.kv("after_upsert_count", kv.count()))
    print(S.kv("read_back", kv.get("ent-001")["description"]))
    kv.delete("ent-001")
    print(S.kv("after_delete_count", kv.count()))

    print(S.section("6.2 向量存储：写 → 读 → 删"))
    vs = VectorStorage()
    vs.upsert("chk-9999", "演示片段：用于向量写读对照", "chunk", payload={"doc_id": "doc-x"})
    hits = vs.query("演示片段", top_k=3, kind="chunk")
    print(S.kv("after_upsert_count", vs.count()))
    print(S.kv("read_back", [h["id"] for h in hits]))
    vs.delete(["chk-9999"])
    print(S.kv("after_delete_count", vs.count()))

    print(S.section("6.3 图存储：写 → 读 → 删"))
    graph = GraphStorage()
    graph.upsert_node(EntityNode(name="测试实体", type="concept", description="演示节点"))
    graph.upsert_edge(Relation(src="测试实体", tgt="另一实体", description="演示关系", keywords=["演示"]))
    print(S.kv("after_upsert_stats", graph.stats()))
    print(S.kv("neighbors", graph.neighbors("测试实体")))
    graph.delete_node("测试实体")
    graph.delete_node("另一实体")
    print(S.kv("after_delete_stats", graph.stats()))

    print(S.section("6.4 文档状态存储：写 → 读 → 删"))
    ds = DocStatusStorage()
    ds.set_status("doc-x", DocStatus.PENDING)
    print(S.kv("after_upsert_count", ds.count()))
    print(S.kv("read_back", ds.get_status("doc-x")["status"]))
    ds.delete("doc-x")
    print(S.kv("after_delete_count", ds.count()))

    print(S.section("6.5 引擎基线：插入 4 篇 → 删除 doc-b 前后对比"))
    engine, _ = S.build_engine()
    print(S.kv("before_delete", engine.astats()))
    removed = engine.delete_doc("doc-b")
    print(S.kv("delete_result", removed))
    print(S.kv("after_delete", engine.astats()))

    print(S.section("6.6 真实侧默认后端"))
    print(S.kv("default_backends", {
        "kv": "JsonKVStorage",
        "vector": "NanoVectorDBStorage",
        "graph": "NetworkXStorage",
        "doc_status": "JsonDocStatusStorage",
    }))


if __name__ == "__main__":
    main()
