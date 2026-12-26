#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_13_router.py —— 第 13 章 路由：RouterRetriever / RouterQueryEngine / 选择器

对应章节：第 13 章（RAG 组成 7 · 路由检索器）
真实源码：
  llama_index/core/retrievers/router_retriever.py（RouterRetriever）
  llama_index/core/query_engine/router_query_engine.py（RouterQueryEngine）
  llama_index/core/selectors/llm_selectors.py（LLMSingleSelector）
  llama_index/core/tools/retriever_tool.py / query_engine_tool.py
mini 模块：mini_llamaindex/retrievers.py（RouterRetriever / LLMSingleSelector）、mini_llamaindex/tools.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_13_router.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402
from llama_index.core.tools import RetrieverTool, QueryEngineTool  # noqa: E402
from llama_index.core.retrievers import RouterRetriever  # noqa: E402
from llama_index.core.selectors import LLMSingleSelector  # noqa: E402
from llama_index.core.query_engine import RouterQueryEngine  # noqa: E402

import mini_llamaindex as m  # noqa: E402

A_IDS = ("d_harness", "d_alum")
B_IDS = ("d_pred", "d_logi")
Q_A = "铜价上涨对线束单价的影响"
Q_B = "动力电池包季度成本预测"
QE_A = "铝合金冲压件轻量化收益"
QE_B = "可循环包装返空运费"


def pick(ids):
    return [x for x in COST_CORPUS if x["id"] in ids]


def real_docs(rows):
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in rows]


def mini_docs(rows):
    return [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in rows]


def ref_set(nodes):
    return sorted(n.node.ref_doc_id for n in nodes)


def main() -> None:
    section("1. 真实侧：两个索引、两个工具，RouterRetriever 脚本化路由")
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答")
    idxA = VectorStoreIndex.from_documents(real_docs(pick(A_IDS)), embed_model=Settings.embed_model)
    idxB = VectorStoreIndex.from_documents(real_docs(pick(B_IDS)), embed_model=Settings.embed_model)
    ta = RetrieverTool.from_defaults(idxA.as_retriever(), name="line_material", description="线束与材料选型")
    tb = RetrieverTool.from_defaults(idxB.as_retriever(), name="pred_logi", description="成本预测与物流")

    r_state = {"i": 0}

    def r_handler(_prompt: str) -> str:
        r_state["i"] += 1
        choice = 1 if r_state["i"] % 2 == 1 else 2
        return '[{"choice": %d, "reason": "scripted choice %d"}]' % (choice, choice)

    r_sel_llm = ScriptedLLM(r_handler)
    r_sel = LLMSingleSelector.from_defaults(llm=r_sel_llm)
    r_rr = RouterRetriever(selector=r_sel, retriever_tools=[ta, tb], llm=r_sel_llm)
    r_rr_a = ref_set(r_rr.retrieve(Q_A))
    r_rr_b = ref_set(r_rr.retrieve(Q_B))
    kv("查询 A 命中出处", r_rr_a)
    kv("查询 B 命中出处", r_rr_b)

    section("2. 真实侧：RouterQueryEngine 两次查询命中不同索引")
    qta = QueryEngineTool.from_defaults(idxA.as_query_engine(), name="line_material", description="线束与材料选型")
    qtb = QueryEngineTool.from_defaults(idxB.as_query_engine(), name="pred_logi", description="成本预测与物流")
    r_qe = RouterQueryEngine(selector=r_sel, query_engine_tools=[qta, qtb], llm=r_sel_llm)
    r_qe_a = ref_set(r_qe.query(QE_A).source_nodes)
    r_qe_b = ref_set(r_qe.query(QE_B).source_nodes)
    kv("引擎查询 A 命中出处", r_qe_a)
    kv("引擎查询 B 命中出处", r_qe_b)

    section("3. mini 侧：两个索引、两个检索器，RouterRetriever 脚本化路由")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答")
    m_idxA = m.VectorStoreIndex.from_documents(mini_docs(pick(A_IDS)), embed_model=m.Settings.embed_model)
    m_idxB = m.VectorStoreIndex.from_documents(mini_docs(pick(B_IDS)), embed_model=m.Settings.embed_model)
    m_ra, m_rb = m_idxA.as_retriever(), m_idxB.as_retriever()

    m_state = {"i": 0}

    def m_handler(_prompt: str) -> str:
        m_state["i"] += 1
        return "1" if m_state["i"] % 2 == 1 else "2"

    m_sel_llm = m.ScriptedLLM(m_handler)
    m_sel = m.LLMSingleSelector(m_sel_llm)
    m_rr = m.RouterRetriever(selector=m_sel, retriever_dict={"line_material": m_ra, "pred_logi": m_rb})
    m_rr_a = ref_set(m_rr.retrieve(Q_A))
    m_rr_b = ref_set(m_rr.retrieve(Q_B))
    kv("查询 A 命中出处", m_rr_a)
    kv("查询 B 命中出处", m_rr_b)
    kv("mini 最近一次选择", m_rr.last_selection)

    section("4. mini 侧：RouterQueryEngine 实现情况")
    kv("mini 是否实现 RouterQueryEngine", hasattr(m, "RouterQueryEngine"))
    if hasattr(m, "RouterQueryEngine"):
        m_qta = m.QueryEngineTool.from_defaults(m_idxA.as_query_engine(), name="line_material", description="线束与材料选型")
        m_qtb = m.QueryEngineTool.from_defaults(m_idxB.as_query_engine(), name="pred_logi", description="成本预测与物流")
        m_qe = m.RouterQueryEngine(selector=m_sel, query_engine_tools={"line_material": m_qta, "pred_logi": m_qtb}, llm=m_sel_llm)
        kv("引擎查询 A 命中出处", ref_set(m_qe.query(QE_A).source_nodes))
        kv("引擎查询 B 命中出处", ref_set(m_qe.query(QE_B).source_nodes))
    else:
        kv("降级说明", "mini 内核未实现 RouterQueryEngine，本案例仅对照 RouterRetriever；"
                     "真实侧的查询引擎路由能力在 mini 中暂缺，不伪造输出")

    section("5. 对照小结")
    kv("一致性 路由查询 A 命中出处 real=mini", r_rr_a == m_rr_a)
    kv("一致性 路由查询 B 命中出处 real=mini", r_rr_b == m_rr_b)
    kv("一致性 引擎查询 A 均落到材料/线束索引", set(r_qe_a) <= set(A_IDS))
    kv("已知差异", "真实 RouterRetriever 接收 RetrieverTool 列表、选择器解析 JSON 列表 [{choice, reason}]；"
                 "mini RouterRetriever 接收 {名称: 检索器} 字典、选择器正则解析首个整数；"
                 "mini 未实现 RouterQueryEngine，真实侧该引擎路由路径在 mini 中缺失")


if __name__ == "__main__":
    main()
