#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_27_multi_agent.py —— 第 27 章 多智能体：AgentWorkflow 编排与 handoff

对应章节：第 27 章（RAG 组成 11 · 多代理编排）
真实源码：llama_index/core/agent/workflow/multi_agent_workflow.py（AgentWorkflow）、
          function_agent.py（FunctionAgent）、workflow_events.py（ToolCallResult / AgentOutput）
mini 模块：mini_llamaindex/agents.py（AgentWorkflow / FunctionAgent / ScriptedFunctionLLM）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_27_multi_agent.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ScriptedFunctionCallingLLM, run_async, section, kv  # noqa: E402

from llama_index.core.agent.workflow import AgentWorkflow, FunctionAgent  # noqa: E402
from llama_index.core.tools import FunctionTool  # noqa: E402

import mini_llamaindex as m  # noqa: E402


def price_of(item: str) -> str:
    """查零件单价（教学脚本）。"""
    return f"{item}: 单价 12.5 元"


def triage_plan(messages, tool_names):
    return ("tool", "handoff", {"to_agent": "cost_agent", "reason": "价格问题"})


def make_cost_plan():
    n = {"i": 0}

    def plan(messages, tool_names):
        n["i"] += 1
        if n["i"] == 1:
            return ("tool", "price_of", {"item": "线束"})
        return ("answer", "线束单价 12.5 元")

    return plan


def mini_triage_plan(messages, tool_names):
    return ("tool", "transfer_to_cost_agent", {})


def main() -> None:
    section("1. 真实侧：triage 交接给 cost_agent，cost 调工具后回答")
    r_tool = FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    r_triage = FunctionAgent(
        name="triage", description="分诊代理",
        llm=ScriptedFunctionCallingLLM(triage_plan), tools=[],
        can_handoff_to=["cost_agent"], streaming=False)
    r_cost = FunctionAgent(
        name="cost_agent", description="报价代理",
        llm=ScriptedFunctionCallingLLM(make_cost_plan()), tools=[r_tool], streaming=False)
    r_wf = AgentWorkflow(agents=[r_triage, r_cost], root_agent="triage")

    async def run_real() -> tuple[str, int, list[str], list[str]]:
        handler = r_wf.run(user_msg="线束多少钱")
        handoff_n = 0
        async for ev in handler.stream_events():
            if ev.__class__.__name__ == "ToolCallResult" and getattr(ev, "tool_name", "") == "handoff":
                handoff_n += 1
        out = await handler
        triage_tools = [t.metadata.name for t in await r_wf.get_tools("triage")]
        cost_tools = [t.metadata.name for t in await r_wf.get_tools("cost_agent")]
        return out.response.content, handoff_n, triage_tools, cost_tools

    r_answer, r_handoff, r_triage_tools, r_cost_tools = run_async(run_real())
    kv("triage 工具集", r_triage_tools)
    kv("cost_agent 工具集", r_cost_tools)
    kv("最终答案", r_answer)
    kv("handoff 次数", r_handoff)

    section("2. mini 侧：transfer_to_<name> 约定交接")
    m_tool = m.FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    m_triage = m.FunctionAgent(
        name="triage", description="分诊代理",
        llm=m.ScriptedFunctionLLM(mini_triage_plan), tools=[],
        can_handoff_to=["cost_agent"])
    m_cost = m.FunctionAgent(
        name="cost_agent", description="报价代理",
        llm=m.ScriptedFunctionLLM(make_cost_plan()), tools=[m_tool])
    m_wf = m.AgentWorkflow(agents=[m_triage, m_cost], root_agent="triage")
    m_answer = m_wf.run("线束多少钱")
    kv("triage 工具集", m_triage.tool_names)
    kv("cost_agent 工具集", m_cost.tool_names)
    kv("最终答案", m_answer)
    kv("handoff 记录", m_wf.handoffs)

    section("3. 对照小结")
    kv("一致性 最终答案一致", r_answer == m_answer)
    kv("一致性 handoff 次数一致", r_handoff == len(m_wf.handoffs) == 1)
    kv("已知差异", "真实侧自动生成的交接工具名是 handoff（参数 to_agent / reason），mini 侧按 transfer_to_<agent_name> 约定识别；"
                 "真实侧交接次数从事件流 ToolCallResult(tool_name=='handoff') 统计，mini 侧直接读 workflow.handoffs；"
                 "真实多代理跑在 Workflow 事件循环（async handler），mini 是同步循环，跨轮状态挂在 self.state")


if __name__ == "__main__":
    main()
