#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_29_capstone_cost_kb.py —— 第 29 章 综合案例：成本知识库端到端链路

对应章节：第 29 章（综合案例 · 车型成本知识库）
真实源码：llama_index/core/retrievers/router_retriever.py、postprocessor/node.py（SimilarityPostprocessor）、
          query_engine/retriever_query_engine.py、response_synthesizers/factory.py、
          chat_engine/context.py、agent/workflow/react_agent.py、evaluation/faithfulness.py
mini 模块：mini_llamaindex/retrievers.py、postprocessors.py、synthesize.py、chat_engine.py、agents.py、evaluation.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_29_capstone_cost_kb.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, run_async, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402
from llama_index.core.retrievers import RouterRetriever  # noqa: E402
from llama_index.core.selectors import LLMSingleSelector  # noqa: E402
from llama_index.core.tools import RetrieverTool, QueryEngineTool  # noqa: E402
from llama_index.core.postprocessor import SimilarityPostprocessor  # noqa: E402
from llama_index.core.query_engine import RetrieverQueryEngine  # noqa: E402
from llama_index.core.response_synthesizers.factory import get_response_synthesizer  # noqa: E402
from llama_index.core.response_synthesizers.type import ResponseMode  # noqa: E402
from llama_index.core.chat_engine import ContextChatEngine  # noqa: E402
from llama_index.core.evaluation import FaithfulnessEvaluator  # noqa: E402
from llama_index.core.agent.workflow import ReActAgent  # noqa: E402

import mini_llamaindex as m  # noqa: E402

# 6 篇基础语料 + 3 篇补语料，再按 cat 过滤到「线束 / 材料」两个语义面
EXTRA = [
    {"id": "d_harness2", "cat": "线束", "text": "线束成本：端子与连接器约占低压线束三成，线径选择直接影响铜重与装配工时。"},
    {"id": "d_alum2", "cat": "材料", "text": "材料成本：铝合金板坯价格随铝锭波动，热成型件还需考虑模具摊销与良率。"},
    {"id": "d_alum3", "cat": "材料", "text": "材料选型对照：高强钢碰撞件减重有限但成本低，铝合金件减重明显，需在目标成本内权衡。"},
]
FACES = ("线束", "材料")
AGENT_ANSWER = "线束单价 12.5 元"


def react_handler():
    n = {"i": 0}

    def h(prompt: str) -> str:
        n["i"] += 1
        if n["i"] == 1:
            return 'Thought: 查知识库\nAction: kb\nAction Input: {"query": "线束单价"}'
        return f"Thought: 已有依据\nAnswer: {AGENT_ANSWER}"

    return h


def main() -> None:
    rows = [d for d in COST_CORPUS + EXTRA if d["cat"] in FACES]
    harness_rows = [d for d in rows if d["cat"] == "线束"]
    alum_rows = [d for d in rows if d["cat"] == "材料"]

    section("1. 真实侧：双语义面路由 + 相似度过滤 + CompactAndRefine 合成")
    Settings.embed_model = DeterministicEmbedding(16)
    r_sel = ScriptedLLM(lambda _p: '[{"choice": 1, "reason": "线束面"}]')
    r_synth = ScriptedLLM(lambda _p: "依据知识库：线束单价 12.5 元。")
    r_chat = ScriptedLLM(lambda _p: "补充：端子与连接器约占低压线束三成。")
    r_react = ScriptedLLM(react_handler())
    r_eval = ScriptedLLM(lambda _p: "YES")
    Settings.llm = r_synth

    h_idx = VectorStoreIndex.from_documents(
        [Document(doc_id=d["id"], text=d["text"], metadata={"cat": d["cat"]}) for d in harness_rows])
    a_idx = VectorStoreIndex.from_documents(
        [Document(doc_id=d["id"], text=d["text"], metadata={"cat": d["cat"]}) for d in alum_rows])
    r_h_ret = h_idx.as_retriever(similarity_top_k=2)
    r_a_ret = a_idx.as_retriever(similarity_top_k=2)
    r_rr = RouterRetriever(
        selector=LLMSingleSelector.from_defaults(llm=r_sel),
        retriever_tools=[
            RetrieverTool.from_defaults(r_h_ret, name="线束面", description="线束选型与成本"),
            RetrieverTool.from_defaults(r_a_ret, name="材料面", description="材料选型与成本"),
        ], llm=r_sel)
    r_synthesizer = get_response_synthesizer(llm=r_synth, response_mode=ResponseMode.COMPACT)
    r_qe = RetrieverQueryEngine(
        retriever=r_rr, response_synthesizer=r_synthesizer,
        node_postprocessors=[SimilarityPostprocessor(similarity_cutoff=0.2)])
    r_resp = r_qe.query("线束单价受什么影响")
    r_source = [getattr(n.node, "ref_doc_id", None) or n.node.node_id for n in r_resp.source_nodes]
    kv("知识库回答", r_resp.response)
    kv("source_nodes", r_source)

    r_ctx = ContextChatEngine.from_defaults(retriever=r_rr, llm=r_chat)
    r_chat_resp = r_ctx.chat("再补充一句")
    kv("对话引擎追问", r_chat_resp.response)

    r_kb = QueryEngineTool.from_defaults(r_qe, name="kb", description="成本知识库（线束与材料）")

    async def run_real_agent() -> str:
        agent = ReActAgent(tools=[r_kb], llm=r_react, streaming=False)
        out = await agent.run(user_msg="线束单价", max_iterations=5)
        return out.response.content

    r_answer = run_async(run_real_agent())
    kv("代理答题", r_answer)
    r_fr = FaithfulnessEvaluator(r_eval).evaluate_response(query="线束", response=r_resp)
    kv("Faithfulness passing", r_fr.passing)
    kv("Faithfulness score", r_fr.score)
    r_total = len(r_sel.calls) + len(r_synth.calls) + len(r_chat.calls) + len(r_react.calls) + len(r_eval.calls)
    kv("整条链 LLM 调用总数", r_total)

    section("2. mini 侧：同一端到端链路")
    m.Settings.embed_model = m.MockEmbedding(16)
    m_sel = m.ScriptedLLM(lambda _p: "2")
    m_synth = m.ScriptedLLM(lambda _p: "依据知识库：线束单价 12.5 元。")
    m_chat = m.ScriptedLLM(lambda _p: "补充：端子与连接器约占低压线束三成。")
    m_react = m.ScriptedLLM(react_handler())
    m_eval = m.ScriptedLLM(lambda _p: "YES")
    m.Settings.llm = m_synth

    mh_idx = m.VectorStoreIndex.from_documents(
        [m.Document(node_id=d["id"], text=d["text"], metadata={"cat": d["cat"]}) for d in harness_rows])
    ma_idx = m.VectorStoreIndex.from_documents(
        [m.Document(node_id=d["id"], text=d["text"], metadata={"cat": d["cat"]}) for d in alum_rows])
    m_h_ret = mh_idx.as_retriever(similarity_top_k=2)
    m_a_ret = ma_idx.as_retriever(similarity_top_k=2)
    m_rr = m.RouterRetriever(
        selector=m.LLMSingleSelector(m_sel),
        retriever_dict={"线束面": m_h_ret, "材料面": m_a_ret})
    m_qe = m.RetrieverQueryEngine(
        retriever=m_rr, node_postprocessors=[m.SimilarityPostprocessor(0.2)])
    m_resp = m_qe.query("线束单价受什么影响")
    m_source = [getattr(n.node, "ref_doc_id", None) or n.node.node_id for n in m_resp.source_nodes]
    kv("知识库回答", m_resp.response)
    kv("source_nodes", m_source)

    m_ctx = m.ContextChatEngine(retriever=m_rr, llm=m_chat)
    m_chat_resp = m_ctx.chat("再补充一句")
    kv("对话引擎追问", m_chat_resp.response)

    m_kb = m.QueryEngineTool.from_defaults(m_qe, name="kb", description="成本知识库（线束与材料）")
    m_agent = m.ReActAgent(tools=[m_kb], llm=m_react)
    m_answer = m_agent.run("线束单价")
    kv("代理答题", m_answer)
    m_fr = m.FaithfulnessEvaluator(m_eval).evaluate_response(query="线束", response=m_resp)
    kv("mini Faithfulness passing", m_fr["passing"])
    kv("mini Faithfulness score", m_fr["score"])
    m_total = len(m_sel.calls) + len(m_synth.calls) + len(m_chat.calls) + len(m_react.calls) + len(m_eval.calls)
    kv("整条链 LLM 调用总数", m_total)

    section("3. 对照小结")
    kv("一致性 知识库首条来源一致", r_source[:1] == m_source[:1])
    kv("一致性 代理答题一致", r_answer == m_answer)
    kv("一致性 忠实度判定一致", r_fr.passing == m_fr["passing"] == True)
    kv("已知差异", "真实 RouterRetriever 收 RetrieverTool 列表、选择器解析 JSON [{choice, reason}]，mini 收 {名称: 检索器} 字典、"
                 "选择器正则取首个整数；真实 ContextChatEngine.from_defaults 可带 memory/prefix 缺省值，mini 构造即给默认 memory；"
                 "真实 ReActAgent 跑在 Workflow 事件循环（async handler），mini 是同步文本循环；两侧合成器均为 CompactAndRefine，"
                 "相似度过滤阈值同为 0.2")


if __name__ == "__main__":
    main()
