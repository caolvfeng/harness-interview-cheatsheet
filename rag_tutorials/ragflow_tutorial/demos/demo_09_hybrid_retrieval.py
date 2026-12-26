# -*- coding: utf-8 -*-
"""第 9 章 多路召回与融合重排：vector/keyword/hybrid 三路 stats、RRF、加权融合、rerank、阈值截断。

演示 ``hybrid_search`` 在三种 mode 下的召回统计（vector_hits/keyword_hits/fused/kept/rerank）；
``rrf_fuse`` 手算小例子；``weighted_fuse`` 的 min-max 归一化；``rerank`` 覆盖度重排；
以及 ``similarity_threshold`` 截断保留数。

真实锚点：internal/engine/engine.go: DocEngine.Search（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import hybrid_search, rerank, rrf_fuse, weighted_fuse  # noqa: E402


def _brief(result):
    return {
        "stats": result.stats,
        "chunks": [c.id for c in result.chunks],
        "scores": [round(s, 4) for s in result.scores],
    }


def main() -> None:
    fx = S.build_fixture()
    kb_ids = [fx.kb.id]

    # ── 1. 三种召回模式的 stats 与顺序 ──────────────────────────────────
    print(S.section("多路召回 hybrid_search"))
    for mode in ("hybrid", "vector", "keyword"):
        result = hybrid_search(fx.engine, "铜价 线束 报价", kb_ids, mode=mode, top_k=5)
        print(S.kv(mode, _brief(result)))

    # ── 2. RRF 手算：两路排名，score = Σ 1/(k+rank) ─────────────────────
    print(S.section("rrf_fuse 手算小例子"))
    rankings = {"vector": ["chunk-0001", "chunk-0004", "chunk-0003"],
                 "keyword": ["chunk-0004", "chunk-0006", "chunk-0001"]}
    fused = rrf_fuse(rankings, k=60)
    print(S.kv("rankings", rankings))
    print(S.kv("rrf", [{"chunk_id": cid, "score": score} for cid, score in fused]))

    # ── 3. 加权融合：两路分数各自 min-max 归一到 0–1，缺项记 0 ──────────
    print(S.section("weighted_fuse 归一化"))
    vector_hits = [("chunk-0001", 0.9), ("chunk-0004", 0.2)]
    keyword_hits = [("chunk-0004", 0.8), ("chunk-0006", 0.5)]
    weighted = weighted_fuse(vector_hits, keyword_hits, vector_weight=0.3, keyword_weight=0.7)
    print(S.kv("vector_hits", vector_hits))
    print(S.kv("keyword_hits", keyword_hits))
    print(S.kv("weighted", [{"chunk_id": cid, "score": score} for cid, score in weighted]))

    # ── 4. rerank：等权基线分下按 query 词覆盖度重排 ─────────────────────
    print(S.section("rerank 覆盖度重排"))
    base_scores = [0.5] * len(fx.chunks)
    reranked = rerank("铝合金 轻量化 焊接", fx.chunks, base_scores)
    print(S.kv("reranked", [{"chunk_id": c.id, "score": round(s, 4)} for c, s in reranked]))

    print(S.section("hybrid rerank=True 统计"))
    before = hybrid_search(fx.engine, "铝合金 冲压件 焊接", kb_ids, top_k=5, rerank=False)
    after = hybrid_search(fx.engine, "铝合金 冲压件 焊接", kb_ids, top_k=5, rerank=True)
    print(S.kv("rerank_off", _brief(before)))
    print(S.kv("rerank_on", _brief(after)))

    # ── 5. 阈值截断：分数低于 similarity_threshold 的分块被剔除 ─────────
    print(S.section("similarity_threshold 截断"))
    lo = hybrid_search(fx.engine, "铜价 线束 报价", kb_ids, top_k=5, similarity_threshold=0.0)
    hi = hybrid_search(fx.engine, "铜价 线束 报价", kb_ids, top_k=5, similarity_threshold=0.5)
    print(S.kv("threshold_0.0", _brief(lo)))
    print(S.kv("threshold_0.5", _brief(hi)))
    print(S.kv("kept_after_threshold", hi.stats["kept"]))


if __name__ == "__main__":
    main()
