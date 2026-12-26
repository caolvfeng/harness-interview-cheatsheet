# -*- coding: utf-8 -*-
"""tests/test_08_workflow_agents.py

覆盖 RAG 组成：
  - 组成 11–12 工作流：Workflow 扇出与 collect_events 汇聚、同步/协程 step、
    WorkflowRuntimeError（无 StopEvent）、step 类型注解缺失抛 TypeError
  - 组成 11 代理：ReActAgent 两轮收敛与 max_iterations、ReActOutputParser 三种样例
    （tool / answer / 坏 JSON）、ScriptedFunctionLLM + FunctionAgent、
    AgentWorkflow handoff 与 state

对应真实源码（llama-index-core 0.14.27 / workflows 包）：
  - workflows/workflow.py（Workflow 主循环）/ workflows/context.py（Context）/
    workflows/event.py（Event / StartEvent / StopEvent）/ workflows/step.py（@step）/
    workflows/errors.py（WorkflowRuntimeError）
  - agent/react/output_parser.py（ReActOutputParser）/ agent/react/agent.py（ReActAgent）/
    agent/workflow/function_agent.py（FunctionAgent）/
    agent/workflow/multi_agent_workflow.py（AgentWorkflow）

对应 mini 模块：``mini_llamaindex.workflow`` / ``mini_llamaindex.agents``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    AgentWorkflow,
    Context,
    Event,
    FunctionAgent,
    FunctionTool,
    ReActAgent,
    ReActOutputParser,
    ScriptedFunctionLLM,
    ScriptedLLM,
    StartEvent,
    StopEvent,
    Workflow,
    WorkflowRuntimeError,
    step,
)


# ───────────────────────────── 组成 12 · Workflow ─────────────────────────────


class _A(Event):
    pass


class _B(Event):
    pass


class _FanoutWorkflow(Workflow):
    """fork 扇出两条不同类型事件，join 用 collect_events 汇聚后停。"""

    @step
    def fork(self, ctx: Context, ev: StartEvent) -> None:
        ctx.send_event(_A(v=1))
        ctx.send_event(_B(v=2))

    @step
    def join(self, ctx: Context, ev: Event) -> Any:
        gathered = ctx.collect_events(ev, [_A, _B])
        if gathered is not None:
            return StopEvent(result=[g.v for g in gathered])
        return None


class _AsyncWorkflow(Workflow):
    @step
    async def produce(self, ctx: Context, ev: StartEvent) -> Any:
        return StopEvent(result="async-done")


class _DanglingWorkflow(Workflow):
    @step
    def idle(self, ctx: Context, ev: StartEvent) -> None:
        return None


class TestWorkflow(unittest.TestCase):

    def test_fanout_and_collect_events(self):
        wf = _FanoutWorkflow()
        result = wf.run()
        self.assertIsInstance(result, StopEvent)
        self.assertEqual(result.result, [1, 2])

    def test_trace_records_steps(self):
        wf = _FanoutWorkflow()
        wf.run()
        names = [name for name, _ in wf.trace]
        self.assertIn("fork", names)
        self.assertIn("join", names)

    def test_async_step_runs(self):
        wf = _AsyncWorkflow()
        result = wf.run()
        self.assertEqual(result.result, "async-done")

    def test_no_stop_event_raises(self):
        wf = _DanglingWorkflow()
        with self.assertRaises(WorkflowRuntimeError):
            wf.run()

    def test_context_store_and_set(self):
        ctx = Context(Workflow())
        ctx.set("k", "v")
        self.assertEqual(ctx.get("k"), "v")
        self.assertEqual(ctx.get("missing", "d"), "d")

    def test_collect_events_partial_returns_none(self):
        ctx = Context(Workflow())
        self.assertIsNone(ctx.collect_events(_A(v=1), [_A, _B]))

    def test_collect_events_full_returns_ordered(self):
        ctx = Context(Workflow())
        first = ctx.collect_events(_A(v=1), [_A, _B])
        self.assertIsNone(first)
        second = ctx.collect_events(_B(v=2), [_A, _B])
        self.assertEqual([e.v for e in second], [1, 2])

    def test_step_missing_annotation_raises(self):
        def bad_step(ctx: Context, ev):  # 缺少 ev 类型注解
            return None

        wf = Workflow()
        with self.assertRaises(TypeError):
            wf.add_step(bad_step)

    def test_step_non_event_annotation_raises(self):
        def bad_step(ctx: Context, ev: str):  # 注解不是 Event 子类
            return None

        wf = Workflow()
        with self.assertRaises(TypeError):
            wf.add_step(bad_step)


# ───────────────────────────── 组成 11 · ReAct ─────────────────────────────


class TestReActOutputParser(unittest.TestCase):

    def test_tool_action(self):
        text = "Thought: 查一下成本\nAction: get_cost\nAction Input: {\"q\": \"线束\"}"
        kind, payload = ReActOutputParser().parse(text, ["get_cost"])
        self.assertEqual(kind, "tool")
        self.assertEqual(payload, ("get_cost", {"q": "线束"}))

    def test_answer(self):
        text = "Thought: 够了\nAnswer: 线束单价上浮 5%"
        kind, payload = ReActOutputParser().parse(text, [])
        self.assertEqual(kind, "response")
        self.assertEqual(payload, "线束单价上浮 5%")

    def test_bad_json_falls_back_to_input(self):
        text = "Action: lookup\nAction Input: 不是合法 JSON"
        kind, payload = ReActOutputParser().parse(text, ["lookup"])
        self.assertEqual(kind, "tool")
        self.assertEqual(payload, ("lookup", {"input": "不是合法 JSON"}))

    def test_no_action_no_answer_returns_raw(self):
        kind, payload = ReActOutputParser().parse("随便一段文本", [])
        self.assertEqual(kind, "response")
        self.assertEqual(payload, "随便一段文本")


class _CountingChatLLM:
    """按轮次脚本化 chat 回复。"""

    def __init__(self, replies: list[str]) -> None:
        self._replies = replies
        self._n = 0
        self.calls: list[str] = []

    def chat(self, messages):
        reply = self._replies[min(self._n, len(self._replies) - 1)]
        self._n += 1
        self.calls.append(reply)
        from mini_llamaindex import ChatResponse, ChatMessage

        return ChatResponse(message=ChatMessage(role="assistant", content=reply))


def _cost_tool() -> FunctionTool:
    def fn(q: str = "") -> str:
        return "线束报价：12 元/米"

    return FunctionTool.from_defaults(fn, name="get_cost")


class TestReActAgent(unittest.TestCase):

    def test_two_rounds_converge(self):
        llm = _CountingChatLLM([
            "Action: get_cost\nAction Input: {\"q\": \"线束\"}",
            "Answer: 线束单价 12 元/米",
        ])
        agent = ReActAgent([_cost_tool()], llm, max_iterations=5)
        out = agent.run("线束多少钱")
        self.assertEqual(out, "线束单价 12 元/米")
        self.assertEqual(agent.last_iterations, 2)
        # 第一轮动作记入 trace
        self.assertEqual(agent.trace[0]["action"][0], "get_cost")
        self.assertEqual(agent.trace[0]["observation"], "线束报价：12 元/米")

    def test_max_iterations_reached(self):
        llm = _CountingChatLLM(["Action: get_cost\nAction Input: {\"q\": \"x\"}"])
        agent = ReActAgent([_cost_tool()], llm, max_iterations=3)
        out = agent.run("一直调工具")
        self.assertEqual(agent.last_iterations, 3)
        self.assertIn("get_cost", out)

    def test_unknown_tool_reports_not_found(self):
        llm = _CountingChatLLM(["Action: missing_tool\nAction Input: {}", "Answer: 收尾"])
        agent = ReActAgent([_cost_tool()], llm, max_iterations=5)
        agent.run("问题")
        self.assertIn("not found", agent.trace[0]["observation"])


# ───────────────────────────── 组成 11 · Function 代理与多代理 ─────────────────────────────


class TestFunctionAgent(unittest.TestCase):

    def test_plan_tool_then_answer(self):
        state = {"n": 0}

        def planner(messages, tool_names):
            state["n"] += 1
            if state["n"] == 1:
                return ("tool", "get_cost", {"q": "线束"})
            return ("answer", "最终答案")

        llm = ScriptedFunctionLLM(planner)
        agent = FunctionAgent([_cost_tool()], llm, name="fa")
        out = agent.run("线束价格")
        self.assertEqual(out, "最终答案")
        self.assertEqual(len(llm.plan_calls), 2)

    def test_llm_without_plan_raises(self):
        agent = FunctionAgent([_cost_tool()], ScriptedLLM(lambda _p: "x"), name="fa")
        with self.assertRaises(TypeError):
            agent.run("问题")

    def test_function_agent_name_and_tools(self):
        llm = ScriptedFunctionLLM(lambda m, t: ("answer", "答"))
        agent = FunctionAgent([_cost_tool()], llm, name="cost-agent", description="成本代理")
        self.assertEqual(agent.name, "cost-agent")
        self.assertEqual(agent.tool_names, ["get_cost"])


class TestAgentWorkflow(unittest.TestCase):

    def test_handoff_between_agents(self):
        llm_a = ScriptedFunctionLLM(lambda m, t: ("tool", "transfer_to_beta", {}))
        llm_b = ScriptedFunctionLLM(lambda m, t: ("answer", "Beta 给出的最终答案"))
        alpha = FunctionAgent([], llm_a, name="alpha")
        beta = FunctionAgent([], llm_b, name="beta")
        wf = AgentWorkflow([alpha, beta], root_agent="alpha")
        out = wf.run("跨代理问题")
        self.assertEqual(out, "Beta 给出的最终答案")
        self.assertEqual(wf.handoffs, [("alpha", "beta")])
        self.assertEqual(wf.state["handoffs"], [("alpha", "beta")])

    def test_root_agent_defaults_to_first(self):
        llm = ScriptedFunctionLLM(lambda m, t: ("answer", "直答"))
        agent = FunctionAgent([], llm, name="only")
        wf = AgentWorkflow([agent])
        self.assertEqual(wf.root_agent, "only")

    def test_agent_workflow_direct_answer_no_handoff(self):
        llm = ScriptedFunctionLLM(lambda m, t: ("answer", "根代理直接回答"))
        wf = AgentWorkflow([FunctionAgent([], llm, name="root")])
        self.assertEqual(wf.run("问题"), "根代理直接回答")
        self.assertEqual(wf.handoffs, [])


if __name__ == "__main__":
    unittest.main()
