"""子代理：委派关联、预算拒绝、取消/超时/失败状态机与契约验收。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.messages import AIMessage, ToolCall  # noqa: E402
from mini_deerflow.models import ModelError, ScriptedChatModel  # noqa: E402
from mini_deerflow.subagents import (  # noqa: E402
    CancelToken,
    SubagentBudget,
    SubagentExecutor,
    SubagentSpec,
    check_contract,
)
from mini_deerflow.tools import ToolRegistry, echo_tool  # noqa: E402


def _spec(**kw) -> SubagentSpec:
    defaults = dict(name="worker", description="w", system_prompt="subagent", allowed_tools=["echo"], max_turns=4)
    defaults.update(kw)
    return SubagentSpec(**defaults)


def _registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(echo_tool())
    return reg


class TestSubagentDelegate(unittest.TestCase):
    def test_delegate_runs_tool_call_and_final_output(self):
        model = ScriptedChatModel(
            [
                AIMessage(
                    content="",
                    tool_calls=[ToolCall(id="c1", name="echo", args={"text": "hi"})],
                ),
                AIMessage(content="final answer"),
            ]
        )
        executor = SubagentExecutor()
        result = executor.delegate(
            _spec(), "task", model=model, registry=_registry(), tool_call_id="parent-call-1"
        )
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.output, "final answer")
        self.assertTrue(result.execution_id.startswith("sa-"))
        self.assertEqual(result.tool_call_id, "parent-call-1")
        self.assertEqual(executor.correlations["parent-call-1"], result.execution_id)
        self.assertEqual(result.turns, 2)
        self.assertGreaterEqual(result.usage["input_tokens"], 1)
        self.assertEqual(result.tool_calls[0]["name"], "echo")

    def test_unauthorized_tool_rejected_but_answer_produced(self):
        model = ScriptedChatModel(
            [
                AIMessage(
                    content="",
                    tool_calls=[ToolCall(id="c1", name="ghost", args={})],
                ),
                AIMessage(content="still delivered"),
            ]
        )
        executor = SubagentExecutor()
        result = executor.delegate(_spec(allowed_tools=["echo"]), "task", model=model, registry=_registry())
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.output, "still delivered")
        tool_event = next(e for e in result.events if e["type"] == "subagent.tool_result")
        self.assertFalse(tool_event["ok"])
        self.assertEqual(tool_event["code"], "tool_not_allowed")
        self.assertFalse(tool_event["retryable"])


class TestSubagentBudget(unittest.TestCase):
    def test_max_total_rejects_new_delegation(self):
        executor = SubagentExecutor(SubagentBudget(max_total=1, max_concurrent=2))
        first = executor.delegate(_spec(), "t1", model=ScriptedChatModel([AIMessage(content="a")]), registry=_registry())
        self.assertEqual(first.status, "completed")
        second = executor.delegate(_spec(), "t2", model=ScriptedChatModel([AIMessage(content="b")]), registry=_registry())
        self.assertEqual(second.status, "rejected")
        self.assertEqual(second.error["code"], "max_total_exceeded")

    def test_max_concurrent_rejects_when_pool_full(self):
        executor = SubagentExecutor(SubagentBudget(max_total=4, max_concurrent=1))
        executor.active.add("sa-zzzz")  # 模拟已有在途子代理
        result = executor.delegate(_spec(), "t", model=ScriptedChatModel([]), registry=_registry())
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.error["code"], "max_concurrent_exceeded")

    def test_max_turns_exhausted(self):
        looping = AIMessage(
            content="",
            tool_calls=[ToolCall(id="c1", name="echo", args={"text": "x"})],
        )
        model = ScriptedChatModel([looping] * 4)
        executor = SubagentExecutor()
        result = executor.delegate(_spec(max_turns=2), "t", model=model, registry=_registry())
        self.assertEqual(result.status, "budget_exhausted")
        self.assertEqual(result.error["code"], "max_turns_exhausted")
        self.assertEqual(result.turns, 2)

    def test_cancel_token_cancels_before_turn(self):
        tool_call = AIMessage(
            content="",
            tool_calls=[ToolCall(id="c1", name="echo", args={"text": "x"})],
        )
        model = ScriptedChatModel([tool_call, tool_call, AIMessage(content="y")])
        executor = SubagentExecutor()
        token = CancelToken(cancel_on_turn=2)
        result = executor.delegate(
            _spec(), "t", model=model, registry=_registry(), cancel_token=token
        )
        self.assertEqual(result.status, "cancelled")
        self.assertEqual(result.error["code"], "cancelled")

    def test_timeout_marks_timeout(self):
        model = ScriptedChatModel([AIMessage(content="x")])
        executor = SubagentExecutor()
        spec = _spec(turn_latency_s=1.0)
        result = executor.delegate(spec, "t", model=model, registry=_registry(), timeout_s=0.1)
        self.assertEqual(result.status, "timeout")
        self.assertEqual(result.error["code"], "timeout")

    def test_model_error_marks_failed(self):
        model = ScriptedChatModel([], fail_with=ModelError("upstream", "boom", retryable=False))
        executor = SubagentExecutor()
        result = executor.delegate(_spec(), "t", model=model, registry=_registry())
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error["code"], "upstream")


class TestContractCheck(unittest.TestCase):
    def _completed(self, output="结论：A 成立。证据见附件。"):
        from mini_deerflow.subagents import SubagentResult

        r = SubagentResult(execution_id="sa-0001", spec_name="w", task="t", status="completed", output=output)
        return r

    def test_ok_when_completed_and_complete(self):
        report = check_contract(self._completed(), required_sections=["结论"])
        self.assertTrue(report.ok)
        self.assertEqual(report.violations, [])

    def test_missing_section_violation(self):
        report = check_contract(self._completed(), required_sections=["参考文献"])
        self.assertFalse(report.ok)
        self.assertTrue(any("缺少必需段落" in v for v in report.violations))

    def test_non_completed_status_violation(self):
        from mini_deerflow.subagents import SubagentResult

        r = SubagentResult(execution_id="sa-0002", spec_name="w", task="t", status="failed", output="")
        report = check_contract(r)
        self.assertFalse(report.ok)
        self.assertTrue(any("completed" in v for v in report.violations))


if __name__ == "__main__":
    unittest.main()
