#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_14_query_transform.py —— 第 14 章 查询变换：HyDE、TransformQueryEngine、SubQuestion

对应章节：第 14 章（RAG 组成 8 · 查询变换与子问题拆解）
真实源码：
  llama_index/core/indices/query/query_transform/hyde.py（HyDEQueryTransform）
  llama_index/core/query_engine/transform_query_engine.py（TransformQueryEngine）
  llama_index/core/query_engine/sub_question_query_engine.py（SubQuestionQueryEngine）
  llama_index/core/question_gen/llm_question_gen.py（LLMQuestionGenerator）
mini 模块：mini_llamaindex/query.py（HyDEQueryTransform / TransformQueryEngine / SubQuestionQueryEngine）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_14_query_transform.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document, QueryBundle  # noqa: E402
from llama_index.core.indices.query.query_transform import HyDEQueryTransform  # noqa: E402
from llama_index.core.query_engine import (  # noqa: E402
    TransformQueryEngine,
    SubQuestionQueryEngine,
)
from llama_index.core.question_gen import LLMQuestionGenerator  # noqa: E402
from llama_index.core.response_synthesizers import get_response_synthesizer  # noqa: E402
from llama_index.core.tools import QueryEngineTool  # noqa: E402

import mini_llamaindex as m  # noqa: E402

Q = "材料和线束成本分别怎么算"


def real_docs():
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def mini_docs():
    return [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def refs(nodes):
    return sorted({n.node.ref_doc_id for n in nodes if n.node.ref_doc_id})


def main() -> None:
    section("1. 真实侧：HyDE 拼接串长度、TransformQueryEngine 的 LLM 调用增量")
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "汇总回答：材料价格影响成本。")
    ridx = VectorStoreIndex.from_documents(real_docs(), embed_model=Settings.embed_model)

    plain_llm = ScriptedLLM(lambda _p: "一段假想的成本工程综述段落。")
    hyde_on = HyDEQueryTransform(llm=plain_llm, include_original=True)
    hyde_off = HyDEQueryTransform(llm=plain_llm, include_original=False)
    r_on = len(hyde_on.run(QueryBundle(query_str=Q)).custom_embedding_strs)
    r_off = len(hyde_off.run(QueryBundle(query_str=Q)).custom_embedding_strs)
    kv("HyDE include_original=True 串数", r_on)
    kv("HyDE include_original=False 串数", r_off)

    tracked = ScriptedLLM(lambda _p: "汇总回答：材料价格影响成本。")
    Settings.llm = tracked
    r_qe = ridx.as_query_engine()
    n0 = len(tracked.calls)
    r_qe.query(Q)
    r_bare = len(tracked.calls) - n0
    r_hyde = HyDEQueryTransform(llm=tracked, include_original=True)
    r_tqe = TransformQueryEngine(r_qe, r_hyde)
    n0 = len(tracked.calls)
    r_tqe.query(Q)
    r_transformed = len(tracked.calls) - n0
    kv("裸查询 LLM 调用次数", r_bare)
    kv("HyDE 包装后 LLM 调用次数", r_transformed)
    kv("变换引擎比裸查询多 1 次", r_transformed == r_bare + 1)

    section("2. 真实侧：SubQuestionQueryEngine 子问题拆解")
    r_sub_llm = ScriptedLLM(lambda _p: '[{"sub_question": "铝合金材料选型", "tool_name": "cost_engine"}, '
                                        '{"sub_question": "线束铜价影响", "tool_name": "cost_engine"}]')
    qta = QueryEngineTool.from_defaults(ridx.as_query_engine(), name="cost_engine", description="成本工程知识库")
    qgen = LLMQuestionGenerator.from_defaults(llm=r_sub_llm)
    syn = get_response_synthesizer(llm=Settings.llm)
    r_subq = SubQuestionQueryEngine(question_gen=qgen, response_synthesizer=syn, query_engine_tools=[qta])
    r_resp = r_subq.query(Q)
    kv("SubQ 命中出处", refs(r_resp.source_nodes))
    kv("SubQ 计划阶段 LLM 调用次数", len(r_sub_llm.calls))

    section("3. mini 侧：HyDE 拼接串长度、TransformQueryEngine 的 LLM 调用增量")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "汇总回答：材料价格影响成本。")
    midx = m.VectorStoreIndex.from_documents(mini_docs(), embed_model=m.Settings.embed_model)

    m_plain = m.ScriptedLLM(lambda _p: "一段假想的成本工程综述段落。")
    m_hyde_on = m.HyDEQueryTransform(llm=m_plain, include_original=True)
    m_hyde_off = m.HyDEQueryTransform(llm=m_plain, include_original=False)
    m_on = len(m_hyde_on.transform(m.QueryBundle(query_str=Q)).embedding_strs)
    m_off = len(m_hyde_off.transform(m.QueryBundle(query_str=Q)).embedding_strs)
    kv("HyDE include_original=True 串数", m_on)
    kv("HyDE include_original=False 串数", m_off)

    m_tracked = m.ScriptedLLM(lambda _p: "汇总回答：材料价格影响成本。")
    m.Settings.llm = m_tracked
    m_qe = midx.as_query_engine()
    n0 = len(m_tracked.calls)
    m_qe.query(Q)
    m_bare = len(m_tracked.calls) - n0
    m_hyde = m.HyDEQueryTransform(llm=m_tracked, include_original=True)
    m_tqe = m.TransformQueryEngine(m_qe, m_hyde)
    n0 = len(m_tracked.calls)
    m_tqe.query(Q)
    m_transformed = len(m_tracked.calls) - n0
    kv("裸查询 LLM 调用次数", m_bare)
    kv("HyDE 包装后 LLM 调用次数", m_transformed)
    kv("变换引擎比裸查询多 1 次", m_transformed == m_bare + 1)

    section("4. mini 侧：SubQuestionQueryEngine 子问题拆解")
    m_sub_llm = m.ScriptedLLM(lambda _p: "铝合金材料选型|cost_engine\n线束铜价影响|cost_engine")
    m_qta = m.QueryEngineTool.from_defaults(midx.as_query_engine(), name="cost_engine", description="成本工程知识库")
    m_subq = m.SubQuestionQueryEngine(query_engine_tools={"cost_engine": m_qta}, llm=m_sub_llm)
    m_resp = m_subq.query(Q)
    kv("SubQ 命中出处", refs(m_resp.source_nodes))
    kv("SubQ 子问题", [r["question"] for r in m_resp.metadata["sub_questions"]])
    kv("SubQ LLM 调用次数", len(m_sub_llm.calls))

    section("5. 对照小结")
    kv("一致性 HyDE=True 串数 real=mini", r_on == m_on == 2)
    kv("一致性 HyDE=False 串数 real=mini", r_off == m_off == 1)
    kv("一致性 SubQ 子问题数量", len(m_resp.metadata["sub_questions"]) == 2 and len(r_sub_llm.calls) >= 1)
    kv("已知差异", "真实 HyDE 无 .transform 方法、经 .run(bundle) 调用，查询串属性为 custom_embedding_strs；"
                 "mini 提供 .transform(bundle)，属性为 embedding_strs；"
                 "真实 SubQ 经 LLMQuestionGenerator + response_synthesizer 构造、子问题走 JSON 列表；"
                 "mini SubQ 直接以 (tools 字典, llm) 构造、子问题走 `问题|工具名` 文本行，且按 node_id 去重")


if __name__ == "__main__":
    main()
