#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_17_fusion.py —— 第 17 章 QueryFusionRetriever：多路检索结果融合

对应章节：第 17 章（RAG 组成 6–7 · 检索与融合）
真实源码：
  - llama-index-core/llama_index/core/retrievers/fusion_retriever.py（FUSION_MODES / QueryFusionRetriever）
mini 模块：mini_llamaindex/retrievers.py（QueryFusionRetriever）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_17_fusion.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import COST_CORPUS, DeterministicEmbedding, ScriptedLLM, fresh_dir, kv, section  # noqa: E402

from llama_index.core import VectorStoreIndex  # noqa: E402
from llama_index.core.retrievers import QueryFusionRetriever  # noqa: E402
from llama_index.core.retrievers.fusion_retriever import FUSION_MODES  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402

import mini_llamaindex as mi  # noqa: E402

QUERY = "线束 铜价 单价 上涨"
ALT_QUERY = "铝合金 轻量化 成本"


def real_docs() -> list[Document]:
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def mini_docs() -> list[mi.Document]:
    return [mi.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


def result_pairs(results) -> list[tuple[float, str]]:
    return [(round(n.score or 0.0, 4), n.node.ref_doc_id) for n in results]


def score_seq(pairs: list[tuple[float, str]]) -> list[float]:
    return [p[0] for p in pairs]


def main() -> None:
    fresh_dir("demo_17")
    results: list[bool] = []

    # ── 1. 两个底层检索器（不同 top_k）────────────────────────────────────────
    section("1. 底层检索器（r1 top_k=2，r2 top_k=3）")
    idx_real = VectorStoreIndex.from_documents(real_docs(), embed_model=DeterministicEmbedding(16))
    r1_real, r2_real = idx_real.as_retriever(similarity_top_k=2), idx_real.as_retriever(similarity_top_k=3)

    idx_mini = mi.VectorStoreIndex.from_documents(mini_docs(), embed_model=mi.MockEmbedding(16))
    r1_mini, r2_mini = idx_mini.as_retriever(similarity_top_k=2), idx_mini.as_retriever(similarity_top_k=3)
    kv("真实侧 可用融合模式 FUSION_MODES", [m.value for m in FUSION_MODES])
    kv("mini 侧 可用融合模式", ["reciprocal_rerank", "relative_score", "dist_based_score", "simple"])

    # ── 2. reciprocal_rerank（RRF，num_queries=1，不调 LLM 生成扩展问题）──────
    section("2. reciprocal_rerank 融合（num_queries=1）")
    llm_r_real = ScriptedLLM(lambda p: ALT_QUERY)
    qfr_real = QueryFusionRetriever(
        retrievers=[r1_real, r2_real], mode="reciprocal_rerank",
        similarity_top_k=3, num_queries=1, llm=llm_r_real, use_async=False,
    )
    real_rrf = result_pairs(qfr_real.retrieve(QUERY))
    kv("真实侧 RRF 结果", real_rrf)
    kv("真实侧 暴露 last_queries 属性", hasattr(qfr_real, "last_queries"))

    llm_r_mini = mi.ScriptedLLM(lambda p: ALT_QUERY)
    qfr_mini = mi.QueryFusionRetriever(
        retrievers=[r1_mini, r2_mini], mode="reciprocal_rerank",
        similarity_top_k=3, num_queries=1, llm=llm_r_mini,
    )
    mini_rrf = result_pairs(qfr_mini.retrieve(QUERY))
    kv("mini 侧 RRF 结果", mini_rrf)
    kv("mini 侧 last_queries", qfr_mini.last_queries)

    results.append(check("RRF 融合后结果条数一致", len(real_rrf), len(mini_rrf)))
    results.append(check("RRF top1 命中文档一致", real_rrf[0][1], mini_rrf[0][1]))
    results.append(check("RRF top1 融合分数一致", real_rrf[0][0], mini_rrf[0][0]))
    results.append(check("RRF (score, ref) 序列一致", real_rrf, mini_rrf))

    # ── 3. relative_score + num_queries=2（1 次 LLM 调用生成扩展问题）─────────
    section("3. relative_score 融合（num_queries=2）")
    llm_s_real = ScriptedLLM(lambda p: ALT_QUERY)
    qfr_s_real = QueryFusionRetriever(
        retrievers=[r1_real], mode="relative_score",
        similarity_top_k=3, num_queries=2, llm=llm_s_real, use_async=False,
    )
    real_rel = result_pairs(qfr_s_real.retrieve(QUERY))
    kv("真实侧 relative_score 条数", len(real_rel))
    kv("真实侧 relative_score 分数多重集(升序)", sorted(score_seq(real_rel)))
    kv("真实侧 query 生成 LLM 调用次数", len(llm_s_real.calls))

    llm_s_mini = mi.ScriptedLLM(lambda p: ALT_QUERY)
    qfr_s_mini = mi.QueryFusionRetriever(
        retrievers=[r1_mini], mode="relative_score",
        similarity_top_k=3, num_queries=2, llm=llm_s_mini,
    )
    mini_rel = result_pairs(qfr_s_mini.retrieve(QUERY))
    kv("mini 侧 relative_score 条数", len(mini_rel))
    kv("mini 侧 relative_score 分数多重集(升序)", sorted(score_seq(mini_rel)))
    kv("mini 侧 query 生成 LLM 调用次数", len(llm_s_mini.calls))

    results.append(check("扩展问题生成 LLM 调用次数一致", len(llm_s_real.calls), len(llm_s_mini.calls)))
    results.append(check("relative_score 结果条数一致", len(real_rel), len(mini_rel)))
    results.append(check("relative_score 分数多重集一致", sorted(score_seq(real_rel)), sorted(score_seq(mini_rel))))

    # ── 4. 对照小结 ───────────────────────────────────────────────────────────
    section("4. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "mini 不支持检索器权重：权重恒为 1；真实侧 QueryFusionRetriever 可传 retriever_weights "
                      "按权重加权各检索器贡献。")
    kv("已知差异 2", "dist_based_score 口径：mini 复用 relative_score 的 MinMax 归一化实现；"
                      "真实侧按分数均值 ±3σ 的距离分做融合。")
    kv("已知差异 3", "relative_score 平局/零分节点的 tie-break 顺序不稳定：mini 以随机 uuid 节点 id 排序，"
                      "真实按结果集插入顺序；因此本案例对 relative_score 只比较条数与分数多重集，不比较文档顺序。")
    kv("已知差异 4", "真实侧不暴露 last_queries；mini 通过 last_queries 记录本轮生成的扩展问题。")


if __name__ == "__main__":
    main()
