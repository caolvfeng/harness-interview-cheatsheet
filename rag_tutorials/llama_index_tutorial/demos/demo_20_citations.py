#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_20_citations.py —— 第 20 章 引用与出处：CitationQueryEngine 与来源节点

对应章节：第 20 章（RAG 组成 9 · 引用编号与 source_nodes）
真实源码：
  - llama-index-core/llama_index/core/query_engine/citation_query_engine.py（CitationQueryEngine）
  - llama-index-core/llama_index/core/query_engine/retriever_query_engine.py（RetrieverQueryEngine）
  - llama-index-core/llama_index/core/postprocessor/node.py（SimilarityPostprocessor）
mini 模块：mini_llamaindex/indices.py、mini_llamaindex/synthesize.py、mini_llamaindex/postprocessors.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_20_citations.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import COST_CORPUS, DeterministicEmbedding, ScriptedLLM, fresh_dir, kv, section  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.postprocessor import SimilarityPostprocessor  # noqa: E402
from llama_index.core.query_engine import CitationQueryEngine  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402

import mini_llamaindex as mi  # noqa: E402

QUERY = "铜价对线束成本的影响"
ANSWER = "根据来源 [1] 与 [2]，线束成本随铜价上涨。"


def real_docs() -> list[Document]:
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def mini_docs() -> list[mi.Document]:
    return [mi.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


def src_summary(nodes) -> list[tuple[float, str]]:
    return [(round(n.score or 0.0, 4), n.node.ref_doc_id) for n in nodes]


def main() -> None:
    fresh_dir("demo_20")
    results: list[bool] = []

    # ── 1. 真实侧 CitationQueryEngine：编号引用 + 来源节点 ────────────────────
    section("1. 真实侧 CitationQueryEngine（similarity_top_k=3）")
    llm_real = ScriptedLLM(lambda p: ANSWER)
    Settings.llm = llm_real
    idx_real = VectorStoreIndex.from_documents(real_docs(), embed_model=DeterministicEmbedding(16))
    cqe_real = CitationQueryEngine.from_args(index=idx_real, llm=llm_real, similarity_top_k=3)
    resp_real = cqe_real.query(QUERY)
    kv("真实侧 回答", repr(resp_real.response))
    kv("真实侧 source_nodes 数", len(resp_real.source_nodes))
    kv("真实侧 来源 (score, ref_doc_id)", src_summary(resp_real.source_nodes))
    kv("真实侧 metadata 键", sorted(str(k) for k in resp_real.metadata))

    # ── 2. mini 侧：CitationQueryEngine 可用性探测 + 普通引擎对照 ──────────────
    section("2. mini 侧 引用引擎可用性与普通引擎对照")
    llm_mini = mi.ScriptedLLM(lambda p: ANSWER)
    mi.Settings.llm = llm_mini
    idx_mini = mi.VectorStoreIndex.from_documents(mini_docs(), embed_model=mi.MockEmbedding(16))
    kv("mini 侧 是否导出 CitationQueryEngine", hasattr(mi, "CitationQueryEngine"))
    if hasattr(mi, "CitationQueryEngine"):
        cqe_mini = mi.CitationQueryEngine.from_args(index=idx_mini, llm=llm_mini, similarity_top_k=3)
        resp_mini = cqe_mini.query(QUERY)
    else:
        kv("mini 侧 说明", "未实现 CitationQueryEngine，下方用普通 RetrieverQueryEngine 对照 source_nodes 契约")
        resp_mini = idx_mini.as_query_engine(similarity_top_k=3).query(QUERY)
    kv("mini 侧 回答", repr(resp_mini.response))
    kv("mini 侧 source_nodes 数", len(resp_mini.source_nodes))
    kv("mini 侧 来源 (score, ref_doc_id)", src_summary(resp_mini.source_nodes))
    kv("mini 侧 metadata 键", sorted(str(k) for k in resp_mini.metadata))

    results.append(check("普通引擎 source_nodes 数一致", len(resp_real.source_nodes), len(resp_mini.source_nodes)))

    # ── 3. 高相似度截断：cutoff=0.9 后无节点通过 ─────────────────────────────
    section("3. SimilarityPostprocessor（similarity_cutoff=0.9）截断现场")
    qe_cut_real = idx_real.as_query_engine(
        node_postprocessors=[SimilarityPostprocessor(similarity_cutoff=0.9)])
    cut_real = qe_cut_real.query(QUERY)
    kv("真实侧 截断后 source_nodes 数", len(cut_real.source_nodes))

    qe_cut_mini = idx_mini.as_query_engine(
        node_postprocessors=[mi.SimilarityPostprocessor(similarity_cutoff=0.9)])
    cut_mini = qe_cut_mini.query(QUERY)
    kv("mini 侧 截断后 source_nodes 数", len(cut_mini.source_nodes))

    results.append(check("截断后 source_nodes 数一致", len(cut_real.source_nodes), len(cut_mini.source_nodes)))

    # ── 4. 对照小结 ───────────────────────────────────────────────────────────
    section("4. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "mini 未实现 CitationQueryEngine：真实侧在回答里注入 [1]/[2] 编号并把来源节点按编号组织；"
                      "mini 普通引擎只回传 source_nodes，不生成引用编号。")
    kv("已知差异 2", "metadata 口径不同：真实侧 metadata 以节点 id 为键；mini 记 llm_calls 等合成元信息。")


if __name__ == "__main__":
    main()
