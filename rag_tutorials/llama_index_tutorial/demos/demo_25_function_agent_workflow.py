#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_25_function_agent_workflow.py —— 第 25 章 FunctionAgent 与 AgentWorkflow

对应章节：第 25 章（RAG 组成 11 · FunctionCalling 代理）
真实源码：llama_index/core/llms/function_calling.py（FunctionCallingLLM 抽象）、
          llama_index/core/agent/workflow/function_agent.py（FunctionAgent）、
          llama_index/core/agent/workflow/multi_agent_workflow.py（AgentWorkflow）
mini 模块：mini_llamaindex/agents.py（FunctionAgent / ScriptedFunctionLLM / AgentWorkflow）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_25_function_agent_workflow.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ScriptedLLM, ScriptedFunctionCallingLLM, run_async, section, kv  # noqa: E402

from llama_index.core.agent.workflow import FunctionAgent, AgentWorkflow  # noqa: E402
from llama_index.core.tools import FunctionTool  # noqa: E402

import mini_llamaindex as m  # noqa: E402


def price_of(item: str) -> str:
    """查零件单价（教学脚本）。"""
    return f"{item}: 单价 12.5 元"


def make_planner():
    n = {"i": 0}

    def planner(messages, tool_names):
        n["i"] += 1
        if n["i"] == 1:
            return ("tool", "price_of", {"item": "线束"})
        return ("answer", "线束单价 12.5 元")

    return planner


def main() -> None:
    section("1. 真实侧：FunctionAgent 用脚本化 FC LLM 跑通一轮工具调用")
    r_tool = FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    r_fc = ScriptedFunctionCallingLLM(make_planner())

    async def run_real() -> tuple[str, int]:
        agent = FunctionAgent(tools=[r_tool], llm=r_fc, name="cost_agent",
                               description="报价代理", streaming=False)
        out = await agent.run(user_msg="线束多少钱")
        return out.response.content, len(r_fc.calls)

    r_answer, r_calls = run_async(run_real())
    kv("FunctionAgent 最终答案", r_answer)
    kv("FC LLM 调用次数", r_calls)

    section("2. 真实侧：AgentWorkflow 单代理编排再跑一次")
    r_wf = AgentWorkflow(agents=[FunctionAgent(
        tools=[r_tool], llm=ScriptedFunctionCallingLLM(make_planner()),
        name="cost_agent", description="报价代理", streaming=False)],
        root_agent="cost_agent")

    async def run_real_wf() -> str:
        out = await r_wf.run(user_msg="线束多少钱")
        return out.response.content

    kv("AgentWorkflow 最终答案", run_async(run_real_wf()))

    section("3. 真实侧：普通 LLM 传给 FunctionAgent 的校验报错")
    async def run_bad() -> str:
        bad = FunctionAgent(tools=[r_tool], llm=ScriptedLLM(lambda _p: "线束单价"), streaming=False)
        return await bad.run(user_msg="线束多少钱")
    try:
        run_async(run_bad())
        kv("普通 LLM 构造", "未抛异常")
    except ValueError as exc:
        kv("异常类型", type(exc).__name__)
        kv("异常文案", str(exc)[:50])

    section("4. mini 侧：ScriptedFunctionLLM + FunctionAgent 同流程")
    m_tool = m.FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    m_fc = m.ScriptedFunctionLLM(make_planner())
    m_agent = m.FunctionAgent(tools=[m_tool], llm=m_fc, name="cost_agent", description="报价代理")
    m_answer = m_agent.run("线束多少钱")
    kv("FunctionAgent 最终答案", m_answer)
    kv("FC LLM 规划次数", len(m_fc.plan_calls))

    m_wf = m.AgentWorkflow(agents=[m.FunctionAgent(
        tools=[m_tool], llm=m.ScriptedFunctionLLM(make_planner()),
        name="cost_agent", description="报价代理")], root_agent="cost_agent")
    kv("AgentWorkflow 最终答案", m_wf.run("线束多少钱"))

    section("5. mini 侧：普通 LLM 缺少 plan 协议的报错")
    try:
        m_bad = m.FunctionAgent(tools=[m_tool], llm=m.ScriptedLLM(lambda _p: "线束单价"))
        m_bad.run("线束多少钱")
        kv("普通 LLM 构造", "未抛异常")
    except TypeError as exc:
        kv("异常类型", type(exc).__name__)
        kv("异常文案", str(exc)[:50])

    section("6. 对照小结")
    kv("一致性 单代理答案一致", r_answer == m_answer)
    kv("一致性 FC 调用次数一致", r_calls == len(m_fc.plan_calls) == 2)
    kv("已知差异", "真实侧校验 llm.metadata.is_function_calling_model，不满足抛 ValueError；"
                 "mini 侧校验 LLM 是否实现 plan() 方法，缺失抛 TypeError；"
                 "真实 FunctionAgent/AgentWorkflow 跑在 Workflow 事件循环上（async handler），"
                 "mini 侧是同步循环，handoff 工具名约定为 transfer_to_<name>")


if __name__ == "__main__":
    main()
