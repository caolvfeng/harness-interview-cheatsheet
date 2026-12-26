#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_24_react_agent.py —— 第 24 章 ReActAgent：Thought / Action / Action Input 文本循环

对应章节：第 24 章（RAG 组成 11 · ReAct 代理）
真实源码：llama_index/core/agent/react/output_parser.py（ReActOutputParser）、
          llama_index/core/agent/workflow/react_agent.py（Workflow 版 ReActAgent）
mini 模块：mini_llamaindex/agents.py（ReActAgent / ReActOutputParser）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_24_react_agent.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ScriptedLLM, run_async, section, kv  # noqa: E402

from llama_index.core.agent.workflow import ReActAgent  # noqa: E402
from llama_index.core.agent.react.output_parser import ReActOutputParser  # noqa: E402
from llama_index.core.tools import FunctionTool  # noqa: E402

import mini_llamaindex as m  # noqa: E402

SAMPLE_TOOL = "Thought: 查单价\nAction: price_of\nAction Input: {\"item\": \"线束\"}"
SAMPLE_ANSWER = "Thought: 已拿到\nAnswer: 线束单价 12.5 元"
SAMPLE_BAD = "Thought: 重试\nAction: price_of\nAction Input: 线束"


def price_of(item: str) -> str:
    """查零件单价（教学脚本）。"""
    return f"{item}: 单价 12.5 元"


def react_handler():
    n = {"i": 0}

    def handler(prompt: str) -> str:
        n["i"] += 1
        if n["i"] == 1:
            return SAMPLE_TOOL
        return SAMPLE_ANSWER

    return handler


def main() -> None:
    section("1. 真实侧：两轮收敛的 ReAct 循环")
    r_tool = FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    r_llm = ScriptedLLM(react_handler())

    async def run_real() -> tuple[str, int]:
        agent = ReActAgent(tools=[r_tool], llm=r_llm, streaming=False)
        handler = agent.run(user_msg="线束多少钱", max_iterations=5)
        out = await handler
        return out.response.content, len(r_llm.calls)

    r_answer, r_calls = run_async(run_real())
    kv("最终答案", r_answer)
    kv("LLM 调用次数", r_calls)
    kv("第一轮 prompt 含 Observation 协议", "Observation" in r_llm.calls[0])

    section("2. 真实侧：ReAct 输出解析器三个样例")
    r_parser = ReActOutputParser()
    for label, sample in (("tool 样例", SAMPLE_TOOL), ("answer 样例", SAMPLE_ANSWER), ("非法 JSON 样例", SAMPLE_BAD)):
        try:
            step = r_parser.parse(sample)
            kv(label, f"{type(step).__name__} action={getattr(step, 'action', None)} "
                      f"action_input={getattr(step, 'action_input', None)} "
                      f"response={getattr(step, 'response', None)}")
        except Exception as exc:  # 非法 JSON 真实侧抛 ValueError
            kv(label, f"{type(exc).__name__}: {str(exc)[:40]}")

    section("3. mini 侧：同一脚本协议的同步循环")
    m_tool = m.FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")
    m_llm = m.ScriptedLLM(react_handler())
    m_agent = m.ReActAgent(tools=[m_tool], llm=m_llm)
    m_answer = m_agent.run("线束多少钱")
    kv("最终答案", m_answer)
    kv("LLM 调用次数", len(m_llm.calls))
    kv("达到的迭代轮次", m_agent.last_iterations)

    section("4. mini 侧：解析器三个样例")
    m_parser = m.ReActOutputParser()
    for label, sample in (("tool 样例", SAMPLE_TOOL), ("answer 样例", SAMPLE_ANSWER), ("非法 JSON 样例", SAMPLE_BAD)):
        kv(label, repr(m_parser.parse(sample, ["price_of"])))

    section("5. max_iterations=1 实测")
    # 真实侧：脚本一直要求调工具，一轮上限耗尽后工作流抛运行时错误
    r_llm1 = ScriptedLLM(lambda _p: SAMPLE_TOOL)
    try:
        async def run_real_one() -> str:
            agent = ReActAgent(tools=[r_tool], llm=r_llm1, streaming=False)
            out = await agent.run(user_msg="线束多少钱", max_iterations=1)
            return out.response.content
        run_async(run_real_one())
        kv("真实侧 max_iterations=1", "未抛异常（已收敛）")
    except Exception as exc:
        kv("真实侧 max_iterations=1 异常类型", type(exc).__name__)
        kv("异常文案（前 40 字）", str(exc)[:40])
    m_agent1 = m.ReActAgent(tools=[m_tool], llm=m.ScriptedLLM(lambda _p: SAMPLE_TOOL), max_iterations=1)
    kv("mini 侧 max_iterations=1 返回", m_agent1.run("线束多少钱")[:30])

    section("6. 对照小结")
    kv("一致性 最终答案一致", r_answer == m_answer)
    r_step = r_parser.parse(SAMPLE_TOOL)
    m_step = m_parser.parse(SAMPLE_TOOL, ["price_of"])
    kv("一致性 首轮解析工具名一致", r_step.action == m_step[1][0])
    kv("已知差异", "真实 ReActAgent 是 Workflow 节点图，迭代上限耗尽抛 WorkflowRuntimeError 并带重试/流式；"
                 "mini 是同步文本循环，上限到达返回最后一轮文本；非法 JSON 真实侧抛 ValueError 交上层重试，"
                 "mini 解析失败回退为 {\"input\": 原文}，不抛错")


if __name__ == "__main__":
    main()
