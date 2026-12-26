# -*- coding: utf-8 -*-
"""第 9 章 混合检索与融合 —— BM25 关键词 + 向量两路召回，RRF 融合（k=60 与 k=20 对比）、
词法重排、过滤条件，以及父子块 topK 归并（同一 parent 占一个槽位）。

真实锚点：
- 检索配置字段与 Effective：``internal/types/retrieval_config.go#L14-L41``；
- 融合打分：``internal/application/service/knowledgebase_search_fusion.go#L157-L212``；
- child→parent 合并：``internal/application/service/chat_pipeline/merge.go#L243-L270``；
- 引擎类型：``internal/types/retriever.go#L6-L36``。
mini 模块：mini_weknora/{index,embedding,retrieval}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import ChunkConfig, HybridIndex, LexicalReranker


def main() -> None:
    fx = S.make_store()
    embedder = S.make_embedder()
    index = HybridIndex()
    kb = S.make_kb(fx.store, fx.tenant_a.id, "混合检索库", creator_id=fx.contributor.id)
    S.ingest_policy(fx.store, kb, "travel_expense", index=index, embedder=embedder)
    S.ingest_policy(fx.store, kb, "procurement", index=index, embedder=embedder)
    S.ingest_policy(fx.store, kb, "supplier", index=index, embedder=embedder)

    query = "审批权限 报销 标准"
    print(S.section("9.1 两路召回：关键词 BM25 与向量"))
    kw = index.search_keyword(query, top_k=5)
    vec = index.search_vector(embedder.embed(query), top_k=5)
    print(S.kv("keyword", S.hits_brief(kw)))
    print(S.kv("vector", S.hits_brief(vec)))

    print(S.section("9.2 RRF 融合：k=60 与 k=20 对比"))
    fused_60 = index.rrf_fuse([kw, vec], k=60)
    fused_20 = index.rrf_fuse([kw, vec], k=20)
    print(S.kv("rrf_k60", S.hits_brief(fused_60)))
    print(S.kv("rrf_k20", S.hits_brief(fused_20)))

    print(S.section("9.3 词法重排（覆盖率 + 首现位置）"))
    reranker = LexicalReranker()
    texts = [h["text"] for h in fused_60]
    scored = reranker.rerank(query, texts)
    print(S.kv("rerank", [{"score": round(score, 6), "index": idx} for score, idx in scored]))

    print(S.section("9.4 过滤条件：按 kb_id 收敛"))
    filtered = index.search_keyword(query, top_k=5, filters={"kb_id": kb.id})
    print(S.kv("filtered", S.hits_brief(filtered)))

    print(S.section("9.5 父子块 topK 归并（parent_aware_top_k）"))
    child_index = HybridIndex()
    cfg = ChunkConfig(strategy="parent_child", chunk_size=120, overlap=20, parent_size=300)
    S.ingest_policy(fx.store, kb, "travel_expense", index=child_index, embedder=embedder,
                    chunk_config=cfg)
    hits = child_index.search_keyword("报销 标准", top_k=6)
    parents = {}
    for h in hits:
        parents.setdefault(h["parent_id"], []).append(h)
    picked = HybridIndex.parent_aware_top_k(hits, parents, top_k=3)
    print(S.kv("raw_hit_count", len(hits)))
    print(S.kv("raw_parent_ids", [h["parent_id"] for h in hits]))
    print(S.kv("picked_count", len(picked)))
    print(S.kv("picked_parent_ids", [h["parent_id"] for h in picked]))


if __name__ == "__main__":
    main()
