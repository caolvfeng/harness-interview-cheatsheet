# -*- coding: utf-8 -*-
"""第 6 章 索引与存储 —— HybridIndex 写入/删除/过滤，关键词/向量/混合三路检索，
按 KB 隔离与统计。

真实锚点：
- 检索引擎类型常量 11 个：``internal/types/retriever.go#L8-L26``；
- 检索类型关键词/向量/Web：``internal/types/retriever.go#L31-L36``；
- RetrieveEngine 接口：``internal/types/interfaces/retriever.go#L11-L20``；
- embeddings 表 DDL（halfvec + 唯一键）：``migrations/paradedb/00-init-db.sql#L191-L207``。
mini 模块：mini_weknora/index.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import HybridIndex


def main() -> None:
    fx = S.make_store()
    index = HybridIndex()
    embedder = S.make_embedder()
    kb_a = S.make_kb(fx.store, fx.tenant_a.id, "制度库 A", creator_id=fx.contributor.id)
    kb_b = S.make_kb(fx.store, fx.tenant_a.id, "制度库 B", creator_id=fx.contributor.id)
    S.ingest_policy(fx.store, kb_a, "travel_expense", index=index, embedder=embedder)
    S.ingest_policy(fx.store, kb_b, "supplier", index=index, embedder=embedder)

    print(S.section("6.1 写入后统计（按 KB 隔离）"))
    print(S.kv("stats", index.stats()))

    query = "住宿费标准"
    print(S.section("6.2 三路检索：关键词 / 向量 / 混合"))
    kw = index.search_keyword(query, top_k=3)
    vec = index.search_vector(embedder.embed(query), top_k=3)
    hybrid = index.search_hybrid(query, embedder.embed(query), top_k=3)
    print(S.kv("keyword", S.hits_brief(kw)))
    print(S.kv("vector", S.hits_brief(vec)))
    print(S.kv("hybrid", S.hits_brief(hybrid)))

    print(S.section("6.3 过滤：按 kb_id / kb_ids / tenant_id 隔离"))
    only_a = index.search_keyword(query, top_k=3, filters={"kb_id": kb_a.id})
    only_b = index.search_keyword("供应商考核", top_k=3, filters={"kb_id": kb_b.id})
    print(S.kv("kb_a_hits", S.hits_brief(only_a)))
    print(S.kv("kb_b_hits", S.hits_brief(only_b)))
    tenant_hits = index.search_keyword("报销", top_k=5, filters={"tenant_id": fx.tenant_a.id})
    print(S.kv("tenant_hits", S.hits_brief(tenant_hits)))

    print(S.section("6.4 删除传播：移除一条记录后统计与命中"))
    removed = only_a[0]["id"] if only_a else next(iter(index.records))
    index.delete([removed])
    print(S.kv("removed", removed))
    print(S.kv("stats_after_delete", index.stats()))
    print(S.kv("remaining_in_a", S.hits_brief(
        index.search_keyword(query, top_k=3, filters={"kb_id": kb_a.id}))))

    print(S.section("6.5 索引口径说明"))
    print(S.kv("note", "mini 索引为内存 BM25 + 哈希向量；RRF 融合 k=60，真实侧向量引擎与 DDL 见 retriever.go#L8-L26"))


if __name__ == "__main__":
    main()
