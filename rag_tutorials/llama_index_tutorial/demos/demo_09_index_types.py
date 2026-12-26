#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_09_index_types.py —— 第 9 章 其他索引类型：Summary / KeywordTable / DocumentSummary

对应章节：第 9 章（RAG 组成 4 · 索引编制）
真实源码：
  llama_index/core/indices/list/base.py（SummaryIndex / IndexList）
  llama_index/core/indices/keyword_table/base.py（KeywordTableIndex / KeywordTable）
  llama_index/core/indices/document_summary/base.py（DocumentSummaryIndex）
mini 模块：mini_llamaindex/indices.py（SummaryIndex / KeywordTableIndex；无 DocumentSummaryIndex）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_09_index_types.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, SummaryIndex, KeywordTableIndex, DocumentSummaryIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402

import mini_llamaindex as m  # noqa: E402

DOCS = COST_CORPUS[:3]
QUERY = "成本受哪些因素影响"


def real_docs():
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in DOCS]


def mini_docs():
    return [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in DOCS]


def main() -> None:
    emb = DeterministicEmbedding(embed_dim=16)

    section("1. 真实侧：三种索引与各自的 LLM 调用")
    Settings.embed_model = emb

    # 1.1 SummaryIndex（列表/摘要索引，建库不调 LLM，查询走 tree_summarize）
    llm_s = ScriptedLLM(lambda _p: "汇总回答：成本受材料价格与预测影响。")
    Settings.llm = llm_s
    si = SummaryIndex.from_documents(real_docs(), embed_model=emb)
    r_s_nodes = len(si.index_struct.nodes)
    n0 = len(llm_s.calls)
    r_s_resp = si.as_query_engine().query(QUERY)
    r_s_calls = len(llm_s.calls) - n0
    kv("Summary 节点数", r_s_nodes)
    kv("Summary 查询 LLM 调用次数", r_s_calls)
    kv("Summary source_nodes 数", len(r_s_resp.source_nodes))

    # 1.2 KeywordTableIndex（建表时逐节点调 LLM 抽关键词）
    llm_k = ScriptedLLM(lambda _p: "KEYWORDS: 线束, 材料, 成本, 预测, 物流")
    ki = KeywordTableIndex.from_documents(real_docs(), embed_model=emb, llm=llm_k)
    r_k_build_calls = len(llm_k.calls)
    r_k_keys = sorted(ki.index_struct.table.keys())
    n0 = len(llm_k.calls)
    r_k_resp = ki.as_query_engine().query("成本预测")
    r_k_calls = len(llm_k.calls) - n0
    kv("KeywordTable 建表 LLM 调用次数", r_k_build_calls)
    kv("KeywordTable 关键词", r_k_keys)
    kv("KeywordTable 查询 LLM 调用次数", r_k_calls)
    kv("KeywordTable source_nodes 数", len(r_k_resp.source_nodes))

    # 1.3 DocumentSummaryIndex（建库时逐文档调 LLM 生成摘要）
    r_d_calls = None
    r_d_summaries = None
    try:
        llm_d = ScriptedLLM(lambda _p: "一段固定摘要：成本受材料价格与市场预测影响。")
        di = DocumentSummaryIndex.from_documents(real_docs(), llm=llm_d, embed_model=emb)
        r_d_calls = len(llm_d.calls)
        r_d_summaries = len(di.index_struct.summary_ids)
        kv("DocumentSummary 建库 LLM 调用次数", r_d_calls)
        kv("DocumentSummary 摘要节点数", r_d_summaries)
    except Exception as e:  # noqa: BLE001 - 如实记录失败类型
        kv("DocumentSummary 异常", f"{type(e).__name__}: {str(e)[:120]}")

    section("2. mini 侧：Summary / KeywordTable（DocumentSummary 未实现）")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "汇总回答：成本受材料价格与预测影响。")

    m_si = m.SummaryIndex.from_documents(mini_docs(), embed_model=m.Settings.embed_model)
    m_s_nodes = len(m_si.index_struct.nodes_dict)
    n0 = len(m.Settings.llm.calls)
    m_s_resp = m_si.as_query_engine().query(QUERY)
    m_s_calls = len(m.Settings.llm.calls) - n0
    kv("Summary 节点数", m_s_nodes)
    kv("Summary 查询 LLM 调用次数", m_s_calls)
    kv("Summary source_nodes 数", len(m_s_resp.source_nodes))

    m_ki = m.KeywordTableIndex.from_documents(mini_docs(), embed_model=m.Settings.embed_model)
    m_k_keys = sorted(m_ki.index_struct.table.keys())
    n0 = len(m.Settings.llm.calls)
    m_k_resp = m_ki.as_query_engine().query("成本预测")
    m_k_calls = len(m.Settings.llm.calls) - n0
    kv("KeywordTable 关键词", m_k_keys)
    kv("KeywordTable 查询 LLM 调用次数", m_k_calls)
    kv("KeywordTable source_nodes 数", len(m_k_resp.source_nodes))

    kv("mini 是否实现 DocumentSummaryIndex", hasattr(m, "DocumentSummaryIndex"))
    kv("DocumentSummary 说明", "mini 内核只实现 SummaryIndex / KeywordTableIndex，文档摘要索引未实现")

    section("3. 对照小结")
    kv("一致性 Summary 节点数 real=mini", r_s_nodes == m_s_nodes)
    kv("一致性 Summary source_nodes 数", len(r_s_resp.source_nodes) == len(m_s_resp.source_nodes))
    kv("一致性 KeywordTable 均产出非空关键词表", len(r_k_keys) > 0 and len(m_k_keys) > 0)
    kv("已知差异", "真实 KeywordTable 靠 LLM 逐节点抽词（建表即产生 LLM 调用），mini 用规则词表抽词、不调 LLM；"
                 "真实 DocumentSummary 建库调 LLM 生成摘要，mini 无此索引类型")


if __name__ == "__main__":
    main()
