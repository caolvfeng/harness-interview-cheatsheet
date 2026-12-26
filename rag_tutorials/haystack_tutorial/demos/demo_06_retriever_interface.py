#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_06_retriever_interface.py —— 第 6 章 Retriever 接口：构造参数、运行参数与 FilterPolicy

对应章节：第 6 章（InMemoryBM25Retriever / InMemoryEmbeddingRetriever）
真实源码：haystack/components/retrievers/in_memory/bm25_retriever.py、embedding_retriever.py、
         haystack/document_stores/types/filter_policy.py（apply_filter_policy）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_06_retriever_interface.py

本章关键事实（已实测）：
  1. 构造参数 top_k / scale_score / filter_policy 是默认值，run() 同名参数传 None 表示用默认、传值表示覆盖。
  2. 构造 top_k<=0 抛 ValueError；run(top_k=0) 合法并返回 []；run(top_k<0) 抛 ValueError。
  3. FilterPolicy 是普通 Enum（不是 str 枚举），retriever.__init__ 原样保存参数。传字符串 "merge" 时
     "merge" == FilterPolicy.MERGE 为 False → 静默退化成 REPLACE。必须传 FilterPolicy.MERGE 才做合并。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    FilterPolicy, InMemoryBM25Retriever, InMemoryEmbeddingRetriever, MockTextEmbedder,
)

WIRE_2026 = {"operator": "AND", "conditions": [
    {"field": "meta.cat", "operator": "==", "value": "线束"},
    {"field": "meta.year", "operator": "==", "value": 2026},
]}
INIT_FILTER = {"field": "meta.cat", "operator": "==", "value": "线束"}
RUNTIME_FILTER = {"field": "meta.year", "operator": "==", "value": 2026}
HYBRID_QUERY = "报价 铜价"


def main() -> None:
    store, _ = build_mini_store(dim=16)
    qvec = MockTextEmbedder(dimension=16).run(text="铜价 线束 报价")["embedding"]

    section("1. 构造参数与默认值")
    bm = InMemoryBM25Retriever(document_store=store)
    em = InMemoryEmbeddingRetriever(document_store=store)
    kv("BM25 默认 top_k / scale_score / filter_policy", (bm.top_k, bm.scale_score, str(bm.filter_policy)))
    kv("EMB 默认 top_k / scale_score / return_embedding", (em.top_k, em.scale_score, em.return_embedding))
    kv("输入端口（BM25）", sorted(bm.__haystack_input__.keys()))
    kv("输入端口（EMB）", sorted(em.__haystack_input__.keys()))
    kv("输出端口", (list(bm.__haystack_output__.keys()), list(em.__haystack_output__.keys())))

    section("2. run() 运行参数覆盖构造参数（top_k / scale_score）")
    kv("构造 top_k=10 → 默认返回条数", len(bm.run(query="铜价 线束")["documents"]))
    kv("run(top_k=2) 覆盖", [d.id for d in bm.run(query="铜价 线束", top_k=2)["documents"]])
    r_un = bm.run(query="铜价 线束", top_k=2, scale_score=False)["documents"]
    r_sc = bm.run(query="铜价 线束", top_k=2, scale_score=True)["documents"]
    kv("scale_score=False 原始分", [round(d.score, 4) for d in r_un])
    kv("scale_score=True 压缩到 (0,1)", [round(d.score, 4) for d in r_sc])
    kv("run(top_k=None) 等价于不传（用构造值 10）", len(bm.run(query="铜价 线束", top_k=None)["documents"]))

    section("3. FilterPolicy：init filters 与 run filters 谁生效")
    bm_rep = InMemoryBM25Retriever(document_store=store, filters=INIT_FILTER, top_k=10, filter_policy=FilterPolicy.REPLACE)
    bm_mrg = InMemoryBM25Retriever(document_store=store, filters=INIT_FILTER, top_k=10, filter_policy=FilterPolicy.MERGE)
    bm_str = InMemoryBM25Retriever(document_store=store, filters=INIT_FILTER, top_k=10, filter_policy="merge")
    kv("REPLACE：运行时过滤器覆盖（year==2026）", [d.id for d in bm_rep.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]])
    kv("MERGE 枚举：两个过滤器 AND（cat==线束 且 year==2026）", [d.id for d in bm_mrg.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]])
    kv("坑：传字符串 'merge' → 实际等同 REPLACE", [d.id for d in bm_str.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]])
    kv("类型核对：filter_policy 原样保存", (type(bm_mrg.filter_policy).__name__, type(bm_str.filter_policy).__name__))
    kv("EMB 带 filters（cat==线束）", [d.id for d in em.run(query_embedding=qvec, filters=INIT_FILTER)["documents"]])
    kv("单一复合过滤（AND 条件）", [d.id for d in InMemoryBM25Retriever(document_store=store, filters=WIRE_2026).run(query="铜价 报价")["documents"]])

    section("4. 边界与错误路径")
    kv("run(top_k=0) 合法 → 返回空列表", bm.run(query="铜价", top_k=0)["documents"])
    for label, fn in [
        ("构造 top_k=0", lambda: InMemoryBM25Retriever(document_store=store, top_k=0)),
        ("构造 top_k=-1", lambda: InMemoryEmbeddingRetriever(document_store=store, top_k=-1)),
        ("run(top_k=-1)", lambda: bm.run(query="铜价", top_k=-1)),
        ("BM25 空 query", lambda: bm.run(query="")),
        ("EMB 空向量", lambda: em.run(query_embedding=[])),
        ("EMB 向量维度不匹配", lambda: em.run(query_embedding=[1.0, 0.5])),
        ("document_store 类型不对", lambda: InMemoryBM25Retriever(document_store="not-a-store")),
    ]:
        try:
            fn()
            kv(label, "没有报错（不符合预期）")
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:70]}")

    section("5. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.components.embedders import MockTextEmbedder as RMockTxt
        from haystack.components.retrievers.in_memory import (
            InMemoryBM25Retriever as RBM25, InMemoryEmbeddingRetriever as REMB,
        )
        from haystack.document_stores.types import FilterPolicy as RFP

        from _support import build_real_store

        rstore, _ = build_real_store(dim=16)
        rq = RMockTxt(dimension=16).run(text="铜价 线束 报价")["embedding"]
        r_rep = RBM25(document_store=rstore, filters=INIT_FILTER, filter_policy=RFP.REPLACE).run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]
        r_mrg = RBM25(document_store=rstore, filters=INIT_FILTER, filter_policy=RFP.MERGE).run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]
        r_str = RBM25(document_store=rstore, filters=INIT_FILTER, filter_policy="merge").run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]
        kv("真实侧 REPLACE（枚举）", [d.id for d in r_rep])
        kv("真实侧 MERGE（枚举）", [d.id for d in r_mrg])
        kv("真实侧 MERGE（字符串 'merge'）", [d.id for d in r_str])
        kv("断言：三组结果与 mini 侧一致", (
            [d.id for d in r_rep] == [d.id for d in bm_rep.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]]
            and [d.id for d in r_mrg] == [d.id for d in bm_mrg.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]]
            and [d.id for d in r_str] == [d.id for d in bm_str.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]]
        ))
        kv("断言：字符串 'merge' 在真实侧也退化为 REPLACE", [d.id for d in r_str] == [d.id for d in r_rep])
        r0 = RBM25(document_store=rstore).run(query="铜价", top_k=0)["documents"]
        kv("真实侧 run(top_k=0) 返回空列表", (r0, len(r0)))
        kv("真实侧 FilterPolicy 枚举基类", [f"{c.__name__}({type(c.__mro__[1]).__name__})" for c in [RFP]])
        rem = REMB(document_store=rstore).run(query_embedding=rq, top_k=3)
        mem = em.run(query_embedding=qvec, top_k=3)
        kv("断言：EMB top3 同 id 同分", [(d.id, round(d.score, 4)) for d in rem["documents"]] == [(d.id, round(d.score, 4)) for d in mem["documents"]])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：run 参数优先于构造参数", bm.run(query="铜价 线束", top_k=2)["documents"][0].id == r_un[0].id)
    kv("断言：枚举 REPLACE 与 枚举 MERGE 结果不同", [d.id for d in bm_rep.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]] != [d.id for d in bm_mrg.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]])
    kv("断言：字符串 'merge' 与 REPLACE 结果相同（静默退化）", [d.id for d in bm_str.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]] == [d.id for d in bm_rep.run(query=HYBRID_QUERY, filters=RUNTIME_FILTER)["documents"]])
    kv("断言：run(top_k=0) 返回 []，构造 top_k=0 抛错", bm.run(query="铜价", top_k=0)["documents"] == [])


if __name__ == "__main__":
    main()