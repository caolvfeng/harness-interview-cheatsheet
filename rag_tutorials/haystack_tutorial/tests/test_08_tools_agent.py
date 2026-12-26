# -*- coding: utf-8 -*-
"""tests/test_08_tools_agent.py

覆盖组成 7「工具与 Agent 循环」：
  - @tool 装饰器：从函数签名 + docstring 生成 Tool（name / description / parameters JSON Schema）
  - Tool.invoke：正常调用、缺参数 → ToolInvocationError、函数内异常 → ToolInvocationError
  - Toolset：批量注册、按名查找、to_dict / from_dict
  - Agent：chat_generator 返回 tool_calls → 执行工具 → 把 ChatMessage.from_tool 回灌 → 直到无 tool_calls
  - 失败路径：未知工具、工具抛错（raise_on_tool_invocation_failure=True/False）、达到 max_agent_steps 抛 AgentMaxStepsError
  - exit_conditions：显式给出出口条件；exit_conditions=[] 表示只看 tool_calls
  - 构造校验：chat_generator=None / max_agent_steps=0 / tools 不是 Tool

口径说明：3.6.0 真实 Agent 返回键多了 exit_reason/step_count/token_usage/tool_call_counts，且超步数不抛而是 exit_reason='max_agent_steps'；
mini 按教学口径抛 AgentMaxStepsError，见 docs/mini_deltas.md。

对应真实源码：haystack/tools/{tool,toolset,from_function}.py、haystack/components/agents/agent.py
对应 mini 模块：mini_haystack.tools / agents

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    Agent, AgentMaxStepsError, ChatMessage, ChatRole, MockChatGenerator, Tool, ToolCall, ToolInvocationError, Toolset, tool,
)


@tool
def calc_bom(material_cost: float, process_cost: float) -> float:
    """BOM 成本求和（材料费 + 工序费）。"""
    return material_cost + process_cost


@tool
def explode(x: float) -> float:
    """故意失败的报价工具。"""
    raise RuntimeError("报价字段缺失")


class TestToolDecorator(unittest.TestCase):
    def test_schema_from_signature_and_doc(self):
        self.assertEqual(calc_bom.name, "calc_bom")
        self.assertEqual(calc_bom.description, "BOM 成本求和（材料费 + 工序费）。")
        self.assertEqual(calc_bom.parameters["type"], "object")
        self.assertEqual(calc_bom.parameters["properties"]["material_cost"]["type"], "number")
        self.assertEqual(calc_bom.parameters["properties"]["process_cost"]["type"], "number")
        self.assertIn("material_cost", calc_bom.parameters.get("required", []))
        self.assertIsInstance(calc_bom, Tool)

    def test_invoke_ok(self):
        self.assertEqual(calc_bom.invoke(material_cost=1.5, process_cost=2.0), 3.5)

    def test_invoke_unknown_argument(self):
        with self.assertRaises(ToolInvocationError):
            calc_bom.invoke(material_cost=1.0, process_cost=2.0, ghost=1)

    def test_invoke_missing_argument(self):
        with self.assertRaises(ToolInvocationError):
            calc_bom.invoke(material_cost=1.0)

    def test_invoke_function_error_wrapped(self):
        with self.assertRaises(ToolInvocationError):
            explode.invoke(x=1.0)

    def test_to_dict(self):
        d = calc_bom.to_dict()
        self.assertEqual(sorted(d.keys()), ["description", "name", "parameters"])  # 函数本体不进 to_dict


class TestToolset(unittest.TestCase):
    def test_toolset_index_and_iter(self):
        ts = Toolset(tools=[calc_bom, explode])
        self.assertEqual(len(ts), 2)
        self.assertEqual(ts[0].invoke(material_cost=1, process_cost=1), 2)
        self.assertEqual([t.name for t in ts], ["calc_bom", "explode"])

    def test_toolset_unique_names(self):
        from mini_haystack import ComponentError

        with self.assertRaises(ComponentError):
            Toolset(tools=[calc_bom, calc_bom])


def decide(messages, tools):
    last = messages[-1]
    if last.role == ChatRole.TOOL:
        return f"合计={last.tool_call_result.result}"
    return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="calc_bom", arguments={"material_cost": 120.5, "process_cost": 30.0})])


def make_agent(**kw) -> Agent:
    params = dict(chat_generator=MockChatGenerator(response_fn=decide), tools=[calc_bom], system_prompt="你是成本助手")
    params.update(kw)
    return Agent(**params)


class TestAgent(unittest.TestCase):
    def test_full_tool_loop(self):
        a = make_agent()
        res = a.run(messages=[ChatMessage.from_user("算一下 BOM 成本")])
        self.assertEqual(sorted(res.keys()), ["last_message", "messages"])
        self.assertEqual([m.role.value for m in res["messages"]], ["system", "user", "assistant", "tool", "assistant"])
        self.assertEqual(res["last_message"].text, "合计=150.5")
        self.assertEqual(res["last_message"].role, ChatRole.ASSISTANT)

    def test_plain_answer_no_tool(self):
        a = Agent(chat_generator=MockChatGenerator(responses=["直接回答"]), tools=[calc_bom])
        res = a.run(messages=[ChatMessage.from_user("问")])
        self.assertEqual([m.role.value for m in res["messages"]], ["user", "assistant"])
        self.assertEqual(res["last_message"].text, "直接回答")

    def test_unknown_tool(self):
        def bad(messages, tools):
            if messages[-1].role == ChatRole.TOOL:
                return "工具不存在，放弃"
            return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="ghost", arguments={})])

        a = Agent(chat_generator=MockChatGenerator(response_fn=bad), tools=[calc_bom])
        res = a.run(messages=[ChatMessage.from_user("q")])
        tool_msg = [m for m in res["messages"] if m.role == ChatRole.TOOL][0]
        self.assertTrue(tool_msg.tool_call_result.error)
        self.assertIn("not found", str(tool_msg.tool_call_result.result))
        self.assertEqual(res["last_message"].text, "工具不存在，放弃")

    def test_tool_error_raise_flag(self):
        def bad(messages, tools):
            return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="explode", arguments={"x": 1})])

        a = make_agent(chat_generator=MockChatGenerator(response_fn=bad), tools=[explode], raise_on_tool_invocation_failure=True)
        with self.assertRaises(ToolInvocationError):
            a.run(messages=[ChatMessage.from_user("q")])

    def test_tool_error_swallowed_as_result(self):
        def bad(messages, tools):
            if messages[-1].role == ChatRole.TOOL:
                return "报价工具失败，改走人工"
            return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="explode", arguments={"x": 1})])

        a = make_agent(chat_generator=MockChatGenerator(response_fn=bad), tools=[explode], raise_on_tool_invocation_failure=False)
        res = a.run(messages=[ChatMessage.from_user("q")])
        tool_msg = [m for m in res["messages"] if m.role == ChatRole.TOOL][0]
        self.assertTrue(tool_msg.tool_call_result.error)
        self.assertEqual(res["last_message"].text, "报价工具失败，改走人工")

    def test_max_agent_steps(self):
        def forever(messages, tools):
            return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="calc_bom", arguments={"material_cost": 1, "process_cost": 1})])

        a = make_agent(chat_generator=MockChatGenerator(response_fn=forever), max_agent_steps=3)
        with self.assertRaises(AgentMaxStepsError) as cm:
            a.run(messages=[ChatMessage.from_user("q")])
        self.assertIn("3", str(cm.exception))

    def test_exit_conditions_empty_means_only_tool_calls(self):
        a = make_agent(exit_conditions=[])
        res = a.run(messages=[ChatMessage.from_user("q")])
        self.assertEqual(res["last_message"].text, "合计=150.5")

    def test_init_validation(self):
        with self.assertRaises(ValueError):
            Agent(chat_generator=None)
        with self.assertRaises(ValueError):
            Agent(chat_generator=MockChatGenerator(responses=["a"]), max_agent_steps=0)
        with self.assertRaises((TypeError, ValueError)):
            Agent(chat_generator=MockChatGenerator(responses=["a"]), tools=[object()])

    def test_tool_call_counts_absent_in_mini(self):
        res = make_agent().run(messages=[ChatMessage.from_user("q")])
        self.assertNotIn("exit_reason", res)


if __name__ == "__main__":
    unittest.main(verbosity=2)