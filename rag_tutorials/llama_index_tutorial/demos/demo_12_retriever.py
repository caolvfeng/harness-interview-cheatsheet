#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_12_retriever.py —— 第 12 章 检索器：retrieve / aretrieve / filters / 查询引擎回填

对应章节：第 12 章（RAG 组成 6 · 检索器）
真实源码：
  llama_index/core/indices/vector_store/retrievers/retriever.py（VectorIndexRetriever）
  llama_index/core/vector_stores/filters.py（MetadataFilter / MetadataFilters）
mini 模块：mini_llamaindex/retrievers.py（VectorIndexRetriever）、mini_llamaindex/stores.py（filters）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_12_retriever.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, run_async, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters  # noqa: E402

import mini_llamaindex as m  # noqa: E402

QUERY = "材料铝合金和铜价对成本的影响"
FILTER = MetadataFilters(filters=[MetadataFilter(key="cat", value="材料")])
M_FILTER = m.MetadataFilters(filters=[m.MetadataFilter(key="cat", value="材料")])


def real_docs():
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def mini_docs():
    return [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def brief(nodes):
    return [(round(n.score, 4), n.node.ref_doc_id, n.node.text[:20]) for n in nodes]


def refs(nodes):
    return [n.node.ref_doc_id for n in nodes]


def main() -> None:
    section("1. 真实侧：top3 检索结果、异步检索、filters、引擎回填")
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答")
    ridx = VectorStoreIndex.from_documents(real_docs(), embed_model=Settings.embed_model)
    r_ret = ridx.as_retriever(similarity_top_k=3)
    r_nodes = r_ret.retrieve(QUERY)
    kv("similarity_top_k 可读", r_ret.similarity_top_k)
    kv("top3 (score, ref, text[:20])", brief(r_nodes))

    r_async = run_async(r_ret.aretrieve(QUERY))
    kv("aretrieve 与 retrieve 结果相同", refs(r_async) == refs(r_nodes))

    r_fret = ridx.as_retriever(filters=FILTER)
    r_fnodes = r_fret.retrieve(QUERY)
    kv("filters=材料 命中", refs(r_fnodes))

    r_qe = ridx.as_query_engine(similarity_top_k=3)
    r_qe_nodes = r_qe.retrieve(QUERY)
    kv("qe.retrieve 与 retriever.retrieve 出处一致", refs(r_qe_nodes) == refs(r_nodes))

    section("2. mini 侧：top3 检索结果、异步检索、filters、引擎回填")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答")
    midx = m.VectorStoreIndex.from_documents(mini_docs(), embed_model=m.Settings.embed_model)
    m_ret = midx.as_retriever(similarity_top_k=3)
    m_nodes = m_ret.retrieve(QUERY)
    kv("similarity_top_k 可读", m_ret.similarity_top_k)
    kv("top3 (score, ref, text[:20])", brief(m_nodes))

    m_async = run_async(m_ret.aretrieve(QUERY))
    kv("aretrieve 与 retrieve 结果相同", refs(m_async) == refs(m_nodes))

    m_fnodes = m_ret.retrieve(QUERY, filters=M_FILTER)
    kv("filters=材料 命中", refs(m_fnodes))

    m_qe = midx.as_query_engine(similarity_top_k=3)
    m_qe_nodes = m_qe.retrieve(QUERY)
    kv("qe.retrieve 与 retriever.retrieve 出处一致", refs(m_qe_nodes) == refs(m_nodes))

    section("3. 对照小结")
    kv("一致性 top3 出处序列 real=mini", refs(r_nodes) == refs(m_nodes))
    kv("一致性 filters=材料 命中出处 real=mini", refs(r_fnodes) == refs(m_fnodes))
    kv("一致性 top1 分数 real=mini", round(r_nodes[0].score, 4) == round(m_nodes[0].score, 4))
    kv("一致性 qe.retrieve 出处一致（两侧各自回填）", refs(r_qe_nodes) == refs(r_nodes) and refs(m_qe_nodes) == refs(m_nodes))
    kv("已知差异", "真实 retrieve 不接受 filters 调用参数（只能构造检索器时传入），mini 支持 retrieve 调用时覆盖；"
                 "真实/mini 查询引擎均暴露 retrieve() 回填检索结果；filters 在两侧都以私有属性保存")


if __name__ == "__main__":
    main()
