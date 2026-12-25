#!/usr/bin/env python3
"""demo_23_delegate_subagent.py —— 第 23 章：delegate_task 隔离子代理、独立预算与顺序回填。

对应章节：第 23 章（子代理 delegate_task）。
真实源码：tools/delegate_task_tool.py、tools/delegate_tool_tasks.py、agent/subagents/、
agent/iteration_budget.py（子代理预算独立，父子相加可超过父上限）。
mini_hermes 模块：subagent.py。
"""
from __future__ import annotations

import json

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, ScriptedModel
from mini_hermes.loop import AIAgent
from mini_hermes.subagent import delegate_task, delegate_tasks

work = fresh_dir("demo_23_delegate_subagent")
config = HermesConfig(max_turns=6, delegation_max_iterations=3)
home = HermesHome(work / "home").ensure()


def child_model() -> ScriptedModel:
    return ScriptedModel("scripted", [{"content": "子任务完成：已汇总该区成本。"}])


def make_parent() -> AIAgent:
    return AIAgent(
        ScriptedModel("scripted", [{"content": "父代理答复：已汇总各区。"}]),
        home=home, config=config, child_model_factory=child_model,
    )


section("1. 隔离上下文：子代理只拿任务文本，不继承父对话历史")
parent = make_parent()
parent.chat("先核对本周成本口径")
r = delegate_task(parent, "汇总华东区成本明细", label="east")
kv("结果", dumps({"task_id": r.task_id, "status": r.status, "iterations": r.iterations,
                  "budget": r.budget, "child_msgs": r.child_history_len,
                  "inherited": r.inherited_messages}))
kv("子代理历史条数", r.child_history_len)
kv("父代理历史条数", len(parent.messages))

section("2. 独立预算：子代理一份 IterationBudget，与父代理相加可超父上限")
kv("父代理已用迭代", parent.iteration_budget.used)
kv("子代理预算上限", r.budget)
kv("子代理已用迭代", r.iterations)

section("3. 多任务委派：结果严格按原调用顺序回填（mini 内核串行执行，真实工程并发但同序回填）")
tasks = ["汇总华东区", "汇总华南区", "汇总华北区"]
results = delegate_tasks(parent, tasks, parallel=False)
for i, res in enumerate(results):
    kv(f"task{i + 1}", dumps({"task_id": res.task_id, "status": res.status,
                              "output": res.output, "child_msgs": res.child_history_len}))
kv("回填顺序与任务列表一致", [x.task for x in results] == tasks)

section("4. 委派边界：深度 1 的子代理不能再委派")
grandchild = parent.spawn_child("再委派一层")
again = grandchild._run_agent_loop_tool("delegate_task", {"tasks": ["再拆一个子任务"]})
kv("二层委派结果", dumps(json.loads(again)))
kv("子代理 depth", grandchild.depth)

section("5. 子代理失败不拖垮父代理：错误作为一条工具结果回填")
def _boom(_request: object) -> object:
    raise RuntimeError("子代理后端崩溃")


def failing_child() -> ScriptedModel:
    return ScriptedModel("scripted", [_boom])

broken = AIAgent(ScriptedModel("scripted", [{"content": "父答复"}]), home=home, config=config,
                 child_model_factory=failing_child)
broken.chat("父回合")
err = delegate_task(broken, "跑一个注定失败的子任务")
kv("失败结果", dumps({"status": err.status, "output": err.output[:50]}))
kv("父代理仍保留自身历史", len(broken.messages) == 2)

section("结论")
kv("一句话", "子代理是全新会话、独立预算、只收任务文本；结果回填为一条工具结果，失败被隔离在子代理内；子代理不能再向下委派，depth 是硬边界")
