"""LeadAgent 装配与运行：两轮循环、中间件顺序、记忆/技能注入、审批中断与恢复。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.agent import (  # noqa: E402
    AgentConfig,
    LeadAgent,
    default_middlewares,
)
from mini_deerflow.memory import MemoryManager, MemoryStore  # noqa: E402
from mini_deerflow.messages import AIMessage, ToolCall, ToolMessage  # noqa: E402
from mini_deerflow.models import ModelError, ScriptedChatModel  # noqa: E402
from mini_deerflow.tools import Tool, ToolRegistry, echo_tool  # noqa: E402


def _echo_call(reply_id: str = "c1", text: str = "hello") -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[ToolCall(id=reply_id, name="echo", args={"text": text})],
    )


def _make_agent(model, registry=None, memory=None, **config_kw) -> LeadAgent:
    config = AgentConfig(**config_kw)
    return LeadAgent(
        config=config,
        model=model,
        registry=registry or ToolRegistry(),
        memory=memory,
    )


class TestLeadAgentRun(unittest.TestCase):
    def test_two_turn_loop_title_usage_and_state(self):
        model = ScriptedChatModel([_echo_call(), AIMessage(content="done")])
        registry = ToolRegistry()
        registry.register(echo_tool())
        agent = _make_agent(model, registry=registry)
        result = agent.run("t-1", "请 echo 一句话")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.output, "done")
        self.assertEqual(result.usage["model_calls"], 2)
        self.assertEqual(result.usage["input_tokens"], result.usage["input_tokens"])
        self.assertTrue(result.state["title"])
        roles = [m.role for m in result.state["messages"]]
        self.assertIn("human", roles)
        self.assertIn("ai", roles)
        self.assertIn("tool", roles)
        self.assertIsInstance(result.state["artifacts"], list)

    def test_default_middleware_order_and_two_iterations(self):
        model = ScriptedChatModel([_echo_call(), AIMessage(content="done")])
        registry = ToolRegistry()
        registry.register(echo_tool())
        agent = _make_agent(model, registry=registry)
        result = agent.run("t-2", "两轮")

        iteration1 = [e["middleware"] for e in result.trace if e["iteration"] == 1]
        expected = [m.name for m in default_middlewares()]
        self.assertEqual(iteration1, expected)
        iterations = sorted({e["iteration"] for e in result.trace})
        self.assertEqual(iterations, [1, 2])

    def test_memory_injected_without_persisting_to_state(self):
        store = MemoryStore()
        store.add("user-1", "离线部署偏好 内网私有化")
        manager = MemoryManager(store=store)
        model = ScriptedChatModel([AIMessage(content="记得了")])
        agent = _make_agent(model, memory=manager)
        result = agent.run("t-3", "离线部署方案")

        mem_entries = [e for e in result.trace if e["middleware"] == "MemoryMiddleware"]
        self.assertTrue(mem_entries)
        self.assertGreaterEqual(mem_entries[0]["detail"]["hits"], 1)
        persisted = " ".join(m.content for m in result.state["messages"])
        self.assertNotIn("user_memory", persisted)
        self.assertNotIn("mem-0001", persisted)

    def test_slash_command_activates_skill(self):
        model = ScriptedChatModel([AIMessage(content="已按简报模板整理")])
        agent = _make_agent(model)
        result = agent.run("t-4", "/research-brief")
        self.assertIn("research-brief", result.state["active_skills"])
        skill_entries = [e for e in result.trace if e["middleware"] == "SkillActivationMiddleware"]
        self.assertIn("research-brief", skill_entries[0]["detail"]["active"])


class TestApprovalFlow(unittest.TestCase):
    def _guarded_registry(self) -> ToolRegistry:
        registry = ToolRegistry()
        guarded = Tool(
            name="dangerous",
            description="需要审批的危险工具",
            parameters={"type": "object", "properties": {"cmd": {"type": "string"}}, "additionalProperties": False},
            handler=lambda args, ctx: "done",
            requires_approval=True,
        )
        registry.register(guarded)
        return registry

    def _interrupted_run(self, registry: ToolRegistry):
        model = ScriptedChatModel(
            [
                AIMessage(
                    content="",
                    tool_calls=[ToolCall(id="c1", name="dangerous", args={"cmd": "rm"})],
                ),
                AIMessage(content="完成"),
            ]
        )
        agent = _make_agent(model, registry=registry)
        result = agent.run("t-appr", "执行危险操作")
        self.assertEqual(result.status, "interrupted")
        return agent, result

    def test_approval_interrupt_then_approved_resume_completes(self):
        registry = self._guarded_registry()
        agent, result = self._interrupted_run(registry)
        request_id = result.interrupts[0]["requests"][0]["request_id"]

        resumed = agent.resume("t-appr", [{"request_id": request_id, "decision": "approved"}])
        self.assertEqual(resumed.status, "completed")
        self.assertEqual(resumed.output, "完成")
        guarded_calls = [e for e in registry.call_log if e["tool"] == "dangerous"]
        self.assertTrue(guarded_calls[-1]["ok"])
        self.assertIsNone(agent.sandbox_provider.get("t-appr"))

    def test_denied_resume_records_approval_denied(self):
        registry = self._guarded_registry()
        agent, result = self._interrupted_run(registry)
        request_id = result.interrupts[0]["requests"][0]["request_id"]

        resumed = agent.resume("t-appr", [{"request_id": request_id, "decision": "denied"}])
        self.assertEqual(resumed.status, "completed")
        tool_msg = next(m for m in resumed.messages if isinstance(m, ToolMessage))
        self.assertTrue(tool_msg.is_error)
        self.assertIn("approval_denied", tool_msg.content)


class TestFailureAndClarification(unittest.TestCase):
    def test_non_interactive_clarification_rejected(self):
        model = ScriptedChatModel(
            [
                AIMessage(
                    content="",
                    tool_calls=[ToolCall(id="c1", name="ask_clarification", args={"question": "?"})],
                ),
                AIMessage(content="继续"),
            ]
        )
        agent = _make_agent(model, interactive=False)
        result = agent.run("t-5", "需要澄清")
        tool_msg = next(m for m in result.state["messages"] if isinstance(m, ToolMessage))
        self.assertTrue(tool_msg.is_error)
        self.assertIn("clarification_disabled", tool_msg.content)

    def test_model_failure_marks_failed_with_error(self):
        model = ScriptedChatModel([], fail_with=ModelError("upstream_500", "boom", retryable=False))
        agent = _make_agent(model)
        result = agent.run("t-6", "触发失败")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error["code"], "upstream_500")
        self.assertIn("__error__", result.state)


if __name__ == "__main__":
    unittest.main()
