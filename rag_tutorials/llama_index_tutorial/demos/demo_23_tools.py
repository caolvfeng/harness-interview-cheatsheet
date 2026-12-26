#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_23_tools.py —— 第 23 章 Tool 契约：FunctionTool / QueryEngineTool / RetrieverTool

对应章节：第 23 章（RAG 组成 11 · 工具）
真实源码：llama_index/core/tools/types.py（ToolMetadata / ToolOutput / BaseTool）、
          function_tool.py（FunctionTool）、query_engine.py（QueryEngineTool）、
          retriever_tool.py（RetrieverTool）、calling.py（call_tool 分发）
mini 模块：mini_llamaindex/tools.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_23_tools.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402
from llama_index.core.tools import FunctionTool, QueryEngineTool, RetrieverTool  # noqa: E402
from llama_index.core.tools.calling import call_tool  # noqa: E402

import mini_llamaindex as m  # noqa: E402

SUBSET = ["d_harness", "d_alum"]


def price_of(item: str) -> str:
    """查零件单价（教学脚本）。"""
    return f"{item}: 单价 12.5 元"


def build_real():
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答：线束单价 12.5 元")
    docs = [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS if x["id"] in SUBSET]
    return VectorStoreIndex.from_documents(docs)


def build_mini():
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答：线束单价 12.5 元")
    docs = [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS if x["id"] in SUBSET]
    return m.VectorStoreIndex.from_documents(docs)


def main() -> None:
    section("1. 真实侧：FunctionTool 的元数据与调用")
    r_index = build_real()
    r_tool = FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    kv("metadata.name", r_tool.metadata.name)
    kv("metadata.description", r_tool.metadata.description)
    r_fields = sorted(r_tool.metadata.fn_schema.model_fields.keys())
    kv("fn_schema 字段（pydantic model_fields）", r_fields)
    r_out = r_tool.call(item="线束")
    kv("ToolOutput.content", r_out.content)
    kv("ToolOutput.tool_name", r_out.tool_name)
    kv("ToolOutput.raw_input", dict(r_out.raw_input) if hasattr(r_out, "raw_input") else "无 raw_input 字段")
    r_qe = r_index.as_query_engine(similarity_top_k=2)
    r_qtool = QueryEngineTool.from_defaults(r_qe, name="cost_kb", description="成本知识库问答")
    kv("QueryEngineTool 调用", r_qtool.call("线束选型").content)
    r_rtool = RetrieverTool.from_defaults(r_index.as_retriever(), name="cost_ret", description="成本库检索")
    kv("RetrieverTool 调用（前 30 字）", r_rtool.call("铝合金").content[:30])
    r_dispatch = call_tool(r_tool, {"item": "线束"})
    kv("call_tool 分发结果", r_dispatch.content)

    section("2. mini 侧：同一函数造工具，同一调用口径")
    m_index = build_mini()
    m_tool = m.FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    kv("metadata.name", m_tool.metadata.name)
    kv("metadata.description", m_tool.metadata.description)
    m_params = sorted(m_tool.metadata.parameters.get("properties", {}).keys())
    kv("parameters 字段（JSON schema 简版）", m_params)
    m_out = m_tool.call(item="线束")
    kv("ToolOutput.content", m_out.content)
    kv("ToolOutput.tool_name", m_out.tool_name)
    kv("ToolOutput.raw_output", m_out.raw_output)
    m_qe = m_index.as_query_engine(similarity_top_k=2)
    m_qtool = m.QueryEngineTool.from_defaults(m_qe, name="cost_kb", description="成本知识库问答")
    kv("QueryEngineTool 调用", m_qtool.call("线束选型").content)
    m_rtool = m.RetrieverTool.from_defaults(m_index.as_retriever(), name="cost_ret", description="成本库检索")
    kv("RetrieverTool 调用（前 30 字）", m_rtool.call("铝合金").content[:30])
    # mini 无独立 call_tool 分发函数，等价调用直接走 tool.call(**kwargs)
    m_dispatch = m_tool.call(**{"item": "线束"})
    kv("等价直接调用结果", m_dispatch.content)

    section("3. 对照小结")
    kv("一致性 工具名一致", r_tool.metadata.name == m_tool.metadata.name)
    kv("一致性 ToolOutput.content 一致", r_out.content == m_out.content)
    kv("一致性 QueryEngineTool 回答一致", r_qtool.call("线束选型").content == m_qtool.call("线束选型").content)
    kv("已知差异", "真实侧 schema 是 pydantic 的 fn_schema.model_fields，mini 侧是 metadata.parameters 字典；"
                 "真实侧有独立 tools.calling.call_tool 分发函数，mini 侧直接 tool.call(**kwargs)；"
                 "真实 ToolOutput 带 raw_input/exception/is_error 字段，mini 只保留 content/tool_name/raw_output")


if __name__ == "__main__":
    main()
