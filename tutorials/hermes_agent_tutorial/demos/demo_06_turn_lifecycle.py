#!/usr/bin/env python3
"""demo_06_turn_lifecycle.py —— 第 6/7 章：AIAgent 门面与单轮生命周期（9 步）+ 迭代预算。

对应章节：第 6 章（AIAgent 门面 chat / run_conversation）、第 7 章（迭代循环与 IterationBudget）。
真实源码：run_agent.py（class AIAgent: chat / run_conversation 门面）、
agent/conversation_loop.py（_restore_or_build_system_prompt、_maybe_inject_run_budget_wrapup）、
agent/turn_*.py（step / api_call / api_error / tool_round / context_compaction / finalizer）、
agent/iteration_budget.py。mini_hermes 模块：loop.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import AIAgent, HermesConfig, HermesHome, LLMResponse, ScriptedModel
from mini_hermes.loop import IterationBudget
from mini_hermes import message as M

work = fresh_dir("demo_06_turn_lifecycle")
home = HermesHome(work / "home").ensure()
config = HermesConfig(max_turns=10)

section("1. 脚本化模型：先发起一次 memory 工具调用，再给纯文本答复")
model = ScriptedModel("scripted", [
    LLMResponse(tool_calls=[M.tool_call("c1", "memory", {
        "action": "add", "target": "memory", "content": "偏好：先给结论再给依据"})]),
    LLMResponse(content="已记录偏好：先给结论再给依据。"),
])

section("2. run_conversation 一轮走完：追加用户消息 → 冻结 prompt → 预检 → 迭代循环 → 落库")
agent = AIAgent(model, home=home, config=config)
res = agent.run_conversation("记住我的偏好：先给结论")
kv("final_text", res.final_text)
kv("iterations（预算消耗）", res.iterations)
kv("历史条数", len(agent.messages))
kv("历史角色序列", [m["role"] for m in agent.messages])
kv("事件骨架", [e["type"] for e in res.events])
kv("工具调用事件", dumps([e for e in res.events if e["type"] == "tool_calls"][0]))
kv("工具结果事件", dumps([e for e in res.events if e["type"] == "tool_result"][0]))

section("3. AgentResult 状态位：压缩 / 中断 / 预算耗尽 / 回退")
kv("compressed", res.compressed)
kv("interrupted", res.interrupted)
kv("budget_exhausted", res.budget_exhausted)
kv("fallback_used", res.fallback_used)
kv("session_id", res.session_id)
kv("total_usage", dumps(agent.total_usage))

section("4. IterationBudget：线程安全的 consume / refund，父子各自一份")
budget = IterationBudget(max_total=3)
kv("首次 consume", budget.consume())
kv("二次 consume", budget.consume())
kv("used / remaining", f"{budget.used} / {budget.remaining}")
budget.refund()
kv("refund 后 used", budget.used)
kv("三次 consume 后耗尽", [budget.consume() for _ in range(2)])
kv("耗尽后 consume 返回 False", budget.consume())
kv("耗尽后 remaining", budget.remaining)

section("5. 预算耗尽路径：工具调用一直不停，超过 max_turns 时给出停止答复，不再调模型")
tight_model = ScriptedModel("scripted", [
    LLMResponse(tool_calls=[M.tool_call("c1", "memory", {"action": "add", "target": "memory", "content": "x"})]),
])
tight = AIAgent(tight_model, home=HermesHome(work / "tight").ensure(), config=HermesConfig(max_turns=1))
res_tight = tight.run_conversation("再聊一句")
kv("budget_exhausted", res_tight.budget_exhausted)
kv("停止答复前缀", res_tight.final_text[:12])
kv("只消耗了 1 轮", res_tight.iterations)

section("结论")
kv("一句话", "一轮对话在门面方法里串起持久化、冻结 prompt、预检压缩与迭代循环；每轮受独立 IterationBudget 约束，工具调用成对回填，预算耗尽或被中断都有明确状态位，历史不被脏响应污染")
