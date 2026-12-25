#!/usr/bin/env python3
"""demo_07_interrupt_parallel_budget.py —— 第 7 章：中断、并行工具回填保序与迭代预算耗尽。

对应章节：第 7 章（可中断 API 调用、多工具并发按序回填、IterationBudget 耗尽路径）。
真实源码：agent/conversation_loop.py（_interruptible_api_call、工具结果回填）、
agent/turn_tool_round.py、agent/iteration_budget.py。mini_hermes 模块：loop.py、registry.py。
"""
from __future__ import annotations

import time

from _support import dumps, fresh_dir, kv, section

from mini_hermes import (AIAgent, HermesConfig, HermesHome, LLMResponse, ScriptedModel,
                         message as M)
from mini_hermes.registry import ToolRegistry
from mini_hermes.message import validate_alternation

work = fresh_dir("demo_07_interrupt_parallel_budget")

section("a. 中途打断：worker 线程内触发中断，部分响应被丢弃，不污染历史")
holder: dict = {}

def slow(req: dict) -> dict:
    holder["agent"].interrupt()
    time.sleep(0.03)
    return {"content": "不应被采纳的部分响应"}

interrupt_model = ScriptedModel("scripted", [slow])
interrupt_agent = AIAgent(
    interrupt_model, home=HermesHome(work / "interrupt").ensure(), config=HermesConfig(max_turns=10))
holder["agent"] = interrupt_agent
res_interrupt = interrupt_agent.run_conversation("这条会被中途打断")
kv("interrupted", res_interrupt.interrupted)
kv("历史只剩 user 一条（部分响应未落库）", len(interrupt_agent.messages) == 1)
kv("历史角色序列", [m["role"] for m in interrupt_agent.messages])
kv("events 含 interrupted", any(e["type"] == "interrupted" for e in res_interrupt.events))
kv("最终答复是中断提示", res_interrupt.final_text.startswith("（本轮已被用户中断"))

section("b. 并行工具乱序完成：线程池并发，但 tool 消息按原调用顺序回填")
registry = ToolRegistry()

def make_handler(idx: int, sec: float):
    def _handler() -> str:
        time.sleep(sec)
        return f"result-{idx}"
    return _handler

registry.register("t1", description="工具一", handler=make_handler(1, 0.06))
registry.register("t2", description="工具二", handler=make_handler(2, 0.03))
registry.register("t3", description="工具三", handler=make_handler(3, 0.01))

parallel_model = ScriptedModel("scripted", [
    LLMResponse(tool_calls=[
        M.tool_call("c1", "t1", {}), M.tool_call("c2", "t2", {}), M.tool_call("c3", "t3", {})]),
    LLMResponse(content="三个工具已回填完成。"),
])
parallel_agent = AIAgent(parallel_model, home=HermesHome(work / "parallel").ensure(),
                         registry=registry, config=HermesConfig(max_turns=10))
res_parallel = parallel_agent.run_conversation("并行跑三个工具")
tool_msgs = [m for m in parallel_agent.messages if m["role"] == "tool"]
kv("tool 消息条数", len(tool_msgs))
kv("回填 tool_call_id 顺序", [m["tool_call_id"] for m in tool_msgs])
kv("回填顺序 == 调用顺序", [m["tool_call_id"] for m in tool_msgs] == ["c1", "c2", "c3"])
kv("全历史交替合法", validate_alternation(parallel_agent.messages) == [])
kv("最终答复", res_parallel.final_text)

section("c. 预算耗尽：连续工具调用超过 max_turns，给出停止答复且不再调模型")
budget_model = ScriptedModel("scripted", [
    LLMResponse(tool_calls=[M.tool_call("c1", "t1", {})]),
    LLMResponse(tool_calls=[M.tool_call("c2", "t1", {})]),
    LLMResponse(tool_calls=[M.tool_call("c3", "t1", {})]),
])
budget_agent = AIAgent(budget_model, home=HermesHome(work / "budget").ensure(),
                       registry=registry, config=HermesConfig(max_turns=2))
res_budget = budget_agent.run_conversation("一直调用工具")
kv("budget_exhausted", res_budget.budget_exhausted)
kv("events 含 budget_exhausted", any(e["type"] == "budget_exhausted" for e in res_budget.events))
kv("iteration_budget.used", budget_agent.iteration_budget.used)
kv("停止答复前缀", res_budget.final_text[:12])
kv("耗尽事件记录", dumps([e for e in res_budget.events if e["type"] == "budget_exhausted"][0]))

section("结论")
kv("一句话", "中断在 worker 线程触发后丢弃本次响应、历史不被脏数据污染；多工具并发执行但回填严格按调用顺序成对落库；迭代预算耗尽即停止循环并给出明确状态位，不会无限调模型")
