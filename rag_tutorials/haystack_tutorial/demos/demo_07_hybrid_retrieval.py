#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_07_hybrid_retrieval.py —— 第 7 章 关键词与混合检索：BM25 打分 + DocumentJoiner 的三种合并

对应章节：第 7 章（BM25 / Dense / Hybrid）
真实源码：haystack/document_stores/in_memory/document_store.py（_score_bm25l）、haystack/utils/misc.py（_reciprocal_rank_fusion）、
         haystack/components/joiners/document_joiner.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_07_hybrid_retrieval.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    DocumentJoiner, InMemoryBM25Retriever, InMemoryEmbeddingRetriever, MockTextEmbedder,
)

QUERY = "铜价 线束 报价"


def main() -> None:
    store, _ = build_mini_store(dim=16)
    qvec = MockTextEmbedder(dimension=16).run(text=QUERY)["embedding"]

    section("1. 两路召回：BM25L（词面）与 dot_product（向量）各 top3")
    bm25_hits = InMemoryBM25Retriever(document_store=store, top_k=3).run(query=QUERY)["documents"]
    emb_hits = InMemoryEmbeddingRetriever(document_store=store, top_k=3, scale_score=True).run(query_embedding=qvec)["documents"]
    kv("BM25 原始分 top3", [(d.id, round(d.score, 4)) for d in bm25_hits])
    kv("BM25 scale_score=True（expit(score/8)）", [(d.id, round(d.score, 4)) for d in InMemoryBM25Retriever(document_store=store, top_k=3, scale_score=True).run(query=QUERY)["documents"]])
    kv("向量 top3（scale 后）", [(d.id, round(d.score, 4)) for d in emb_hits])
    kv("两路 top1 是否相同", (bm25_hits[0].id, emb_hits[0].id))

    section("2. DocumentJoiner：CONCATENATE（按 id 去重，留最高分）")
    j_cat = DocumentJoiner(join_mode="concatenate").run(documents=[list(bm25_hits), list(emb_hits)])["documents"]
    kv("合并后条数与顺序", [(d.id, round(d.score, 4)) for d in j_cat])

    section("3. DocumentJoiner：MERGE（加权分求和，权重归一化）")
    j_merge = DocumentJoiner(join_mode="merge", weights=[0.6, 0.4]).run(documents=[list(bm25_hits), list(emb_hits)])["documents"]
    kv("weights=[0.6, 0.4] 合并结果", [(d.id, round(d.score, 4)) for d in j_merge])
    kv("top_k=2 截断", [d.id for d in DocumentJoiner(join_mode="merge", weights=[0.6, 0.4], top_k=2).run(documents=[list(bm25_hits), list(emb_hits)])["documents"]])

    section("4. DocumentJoiner：RECIPROCAL_RANK_FUSION（k=61；只看排名不看原始分）")
    j_rrf = DocumentJoiner(join_mode="reciprocal_rank_fusion", top_k=3).run(documents=[list(bm25_hits), list(emb_hits)])["documents"]
    kv("RRF top3", [(d.id, round(d.score, 4)) for d in j_rrf])
    kv("默认 weights（None → 每路等权 1/n）", DocumentJoiner(join_mode="reciprocal_rank_fusion").weights)
    kv("单路输入时 RRF 分数 = k/(k+rank) 归一到 ~1", [round(d.score, 4) for d in DocumentJoiner(join_mode="reciprocal_rank_fusion").run(documents=[list(bm25_hits)])["documents"]])

    section("5. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.embedders import MockTextEmbedder as RMockTxt
        from haystack.components.joiners import DocumentJoiner as RJoiner
        from haystack.components.retrievers.in_memory import (
            InMemoryBM25Retriever as RBM25, InMemoryEmbeddingRetriever as REMB,
        )

        from _support import build_real_store

        rstore, _ = build_real_store(dim=16)
        rq = RMockTxt(dimension=16).run(text=QUERY)["embedding"]
        rbm = RBM25(document_store=rstore, top_k=3).run(query=QUERY)["documents"]
        remb = REMB(document_store=rstore, top_k=3, scale_score=True).run(query_embedding=rq)["documents"]
        kv("断言：BM25 top3 同 id 同分", [(d.id, round(d.score, 4)) for d in rbm] == [(d.id, round(d.score, 4)) for d in bm25_hits])
        kv("断言：向量 top3 同 id 同分", [(d.id, round(d.score, 4)) for d in remb] == [(d.id, round(d.score, 4)) for d in emb_hits])
        for mode, kw in [("concatenate", {}), ("merge", {"weights": [0.6, 0.4]}), ("reciprocal_rank_fusion", {"top_k": 3})]:
            rj = RJoiner(join_mode=mode, **kw).run(documents=[list(rbm), list(remb)])["documents"]
            mj = DocumentJoiner(join_mode=mode, **kw).run(documents=[list(bm25_hits), list(emb_hits)])["documents"]
            kv(f"断言：joiner {mode} 同 id 同分", [(d.id, round(d.score, 4)) for d in rj] == [(d.id, round(d.score, 4)) for d in mj])
            kv(f"  {mode} 结果", [(d.id, round(float(d.score), 4)) for d in rj])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：RRF top1 是两路都进 top2 的 doc::d_pred（不是任何一路的 top1）", j_rrf[0].id == "doc::d_pred" and len(j_rrf) == 3)
    kv("断言：BM25 的分数与向量分数不可直接相加（量纲不同，所以有 RRF）", bm25_hits[0].score > emb_hits[0].score)
    kv("断言：CONCATENATE 结果按分数降序", [d.score for d in j_cat] == sorted((d.score for d in j_cat), reverse=True))


if __name__ == "__main__":
    main()