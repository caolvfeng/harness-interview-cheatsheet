"""tests/test_loop.py —— AIAgent 单轮生命周期、工具回环、预算、持久化与子代理隔离。"""
from __future__ import annotations

import unittest

from mini_hermes import message as M
from mini_hermes.config import HermesConfig
from mini_hermes.loop import IterationBudget, AIAgent
from mini_hermes.provider import ScriptedModel
from mini_hermes.registry import ToolRegistry
from tests._helpers import mk_home, make_agent, cleanup_home


class TestIterationBudget(unittest.TestCase):
    def test_consume_and_remaining(self):
        b = IterationBudget(3)
        self.assertTrue(b.consume())
        self.assertTrue(b.consume())
        self.assertEqual(b.used, 2)
        self.assertEqual(b.remaining, 1)
        b.refund()
        self.assertEqual(b.used, 1)
        self.assertTrue(b.consume())
        self.assertTrue(b.consume())
        self.assertFalse(b.consume())
        self.assertEqual(b.remaining, 0)


class TestAgentHappyPath(unittest.TestCase):
    def setUp(self):
        self.home = mk_home()

    def tearDown(self):
        cleanup_home(self.home)

    def test_plain_reply(self):
        agent = make_agent(self.home, ["答复 A"])
        res = agent.run_conversation("你好")
        self.assertEqual(res.final_text, "答复 A")
        self.assertEqual(res.iterations, 1)
        self.assertEqual([m["role"] for m in agent.messages], ["user", "assistant"])
        kinds = [e["type"] for e in res.events]
        for expected in ("step", "request", "api_call", "final"):
            self.assertIn(expected, kinds)

    def test_two_turn_history_grows(self):
        agent = make_agent(self.home, ["答一", "答二"])
        agent.run_conversation("第一句")
        res = agent.run_conversation("第二句")
        self.assertEqual(res.final_text, "答二")
        self.assertEqual(len(agent.messages), 4)

    def test_tool_roundtrip(self):
        reg = ToolRegistry()
        reg.register("echo", description="回显", handler=lambda text="": f"ECHO:{text}",
                      parameters={"type": "object", "properties": {"text": {"type": "string"}}})
        model = ScriptedModel("t", [
            {"tool_calls": [M.tool_call("c1", "echo", {"text": "hi"})]},
            {"content": "已回显"},
        ])
        agent = AIAgent(model, home=self.home, config=HermesConfig(max_turns=10), registry=reg)
        res = agent.run_conversation("说 hi")
        self.assertEqual(res.final_text, "已回显")
        roles = [m["role"] for m in agent.messages]
        self.assertEqual(roles, ["user", "assistant", "tool", "assistant"])
        self.assertEqual(agent.messages[2]["content"], "ECHO:hi")

    def test_budget_exhausted(self):
        model = ScriptedModel("t", [
            {"tool_calls": [M.tool_call("c1", "echo", {})]},
            {"content": "不该出现"},
        ])
        reg = ToolRegistry()
        reg.register("echo", description="x", handler=lambda: "ok")
        agent = AIAgent(model, home=self.home, config=HermesConfig(max_turns=1), registry=reg)
        res = agent.run_conversation("触发预算")
        self.assertTrue(res.budget_exhausted)
        self.assertIn("迭代预算", res.final_text)

    def test_llm_error_captured(self):
        model = ScriptedModel("t", [{"raise": "server", "message": "500"}])
        agent = AIAgent(model, home=self.home, config=HermesConfig(max_turns=5))
        res = agent.run_conversation("问一句")
        self.assertIn("模型调用失败", res.final_text)
        self.assertTrue(any(e["type"] == "api_error" for e in res.events))

    def test_persist_and_resume(self):
        agent = make_agent(self.home, ["存下来"])
        agent.run_conversation("第一句")
        sid = agent.session_id
        # 新实例按 session_id 恢复历史
        resumed = AIAgent(ScriptedModel("t", [{"content": "接着聊"}]), home=self.home,
                          config=HermesConfig(), session_id=sid)
        self.assertEqual(len(resumed.messages), 2)
        res = resumed.run_conversation("第二句")
        self.assertEqual(len(resumed.messages), 4)

    def test_memory_loop_tool(self):
        agent = make_agent(self.home, ["记好了"])
        out = agent._run_agent_loop_tool("memory", {"action": "add", "target": "memory", "content": "记住成本口径"})
        import json
        data = json.loads(out)
        self.assertTrue(data["success"])
        self.assertIn("记住成本口径", agent.memory.entries["memory"])

    def test_compress_now_below_threshold(self):
        agent = make_agent(self.home, ["短答"])
        agent.run_conversation("hi")
        msg = agent.compress_now("hygiene")
        self.assertIn("未达卫生压缩阈值", msg)

    def test_interrupt_flag(self):
        agent = make_agent(self.home, ["x"])
        agent.interrupt()
        self.assertTrue(agent._interrupt_event.is_set())

    def test_spawn_child_isolated(self):
        parent = make_agent(self.home, ["父答"])
        parent.run_conversation("父任务")
        child = parent.spawn_child("子任务", label="sub")
        self.assertEqual(child.depth, 1)
        self.assertEqual(child.messages, [])
        self.assertFalse(child.can_delegate)
        self.assertEqual(child.iteration_budget.max_total, parent.config.delegation_max_iterations)
        # 子代理独立预算计数不共享父代理 used
        self.assertEqual(child.iteration_budget.used, 0)


class TestAgentEvents(unittest.TestCase):
    def test_recall_event_uses_callback_bus(self):
        home = mk_home()
        try:
            agent = make_agent(home, ["答"])
            agent.run_conversation("q")
            self.assertTrue(agent.events)
            self.assertEqual(agent.events[0]["type"], "prompt_frozen")
        finally:
            cleanup_home(home)


if __name__ == "__main__":
    unittest.main()
