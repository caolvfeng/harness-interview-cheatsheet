# -*- coding: utf-8 -*-
"""tools / ToolNode / tools_condition / create_react_agent，以及错误类层级。"""
import unittest
from typing import TypedDict

from mini_langgraph import (
    AIMessage,
    CompiledStateGraph,
    END,
    HumanMessage,
    InMemorySaver,
    InvalidUpdateError,
    LangGraphError,
    START,
    StateGraph,
    ToolMessage,
    ToolNode,
    add_messages,
    create_react_agent,
    normalize_tools,
    tool,
    tool_to_openai_schema,
    tools_condition,
)
from mini_langgraph.errors import (
    EmptyChannelError,
    EmptyInputError,
    GraphInterrupt,
    GraphRecursionError,
    GraphValueError,
)


def echo(text=""):
    return f"echo:{text}"


def boom(text=""):
    raise RuntimeError("boom")


class ToolDecoratorTests(unittest.TestCase):
    @tool
    def _multiply(a: int, b: int = 2):
        """Multiply a and b.

        Detailed second line."""
        return a * b

    def test_name_and_description(self):
        self.assertEqual(self._multiply.name, "_multiply")
        self.assertEqual(self._multiply.description, "Multiply a and b.")

    def test_parameters_schema(self):
        params = self._multiply.parameters
        self.assertEqual(params["type"], "object")
        self.assertEqual(params["properties"]["a"]["type"], "integer")
        self.assertEqual(params["properties"]["b"]["type"], "integer")
        self.assertEqual(params["properties"]["b"]["default"], 2)
        self.assertEqual(params["required"], ["a"])

    def test_tool_invoke(self):
        self.assertEqual(self._multiply.invoke({"a": 3, "b": 4}), 12)

    def test_openai_schema(self):
        schema = tool_to_openai_schema(self._multiply)
        self.assertEqual(schema["type"], "function")
        self.assertEqual(schema["function"]["name"], "_multiply")
        self.assertIn("parameters", schema["function"])

    def test_normalize_tools_dict(self):
        tools = normalize_tools([echo, self._multiply])
        self.assertIn("echo", tools)
        self.assertIn("_multiply", tools)

    def test_normalize_tools_unsupported_raises(self):
        with self.assertRaises(TypeError):
            normalize_tools([12345])


class ToolNodeTests(unittest.TestCase):
    def test_single_tool_call(self):
        tn = ToolNode([echo])
        out = tn.invoke({"messages": [
            AIMessage(content="", tool_calls=[{"name": "echo", "args": {"text": "hi"}, "id": "c1"}])
        ]})
        msg = out["messages"][0]
        self.assertIsInstance(msg, ToolMessage)
        self.assertEqual(msg.content, "echo:hi")
        self.assertEqual(msg.tool_call_id, "c1")
        self.assertEqual(msg.name, "echo")
        self.assertEqual(msg.status, "success")

    def test_multiple_tool_calls(self):
        def t1(x=""):
            return f"t1:{x}"

        def t2(y=""):
            return f"t2:{y}"

        tn = ToolNode([t1, t2])
        out = tn.invoke({"messages": [
            AIMessage(content="", tool_calls=[
                {"name": "t1", "args": {"x": "a"}, "id": "c1"},
                {"name": "t2", "args": {"y": "b"}, "id": "c2"},
            ])
        ]})
        msgs = out["messages"]
        self.assertEqual([m.content for m in msgs], ["t1:a", "t2:b"])
        self.assertEqual([m.tool_call_id for m in msgs], ["c1", "c2"])

    def test_unknown_tool_error(self):
        tn = ToolNode([echo])
        out = tn.invoke({"messages": [
            AIMessage(content="", tool_calls=[{"name": "missing", "args": {}, "id": "c1"}])
        ]})
        msg = out["messages"][0]
        self.assertEqual(msg.status, "error")
        self.assertIn("Error: Tool 'missing' not found", msg.content)

    def test_tool_exception_error(self):
        tn = ToolNode([boom])
        out = tn.invoke({"messages": [
            AIMessage(content="", tool_calls=[{"name": "boom", "args": {}, "id": "c1"}])
        ]})
        msg = out["messages"][0]
        self.assertEqual(msg.status, "error")
        self.assertEqual(msg.content, "Error: RuntimeError: boom")

    def test_handle_tool_errors_disabled_raises(self):
        tn = ToolNode([echo], handle_tool_errors=False)
        with self.assertRaises(KeyError):
            tn.invoke({"messages": [
                AIMessage(content="", tool_calls=[{"name": "nope", "args": {}, "id": "c1"}])
            ]})

    def test_empty_messages_raises(self):
        tn = ToolNode([echo])
        with self.assertRaises(ValueError):
            tn.invoke({"messages": []})

    def test_message_without_tool_calls_raises(self):
        tn = ToolNode([echo])
        with self.assertRaises(ValueError):
            tn.invoke({"messages": [HumanMessage(content="hi")]})


class ToolsConditionTests(unittest.TestCase):
    def test_condition_returns_tools(self):
        msg = AIMessage(content="", tool_calls=[{"name": "f", "args": {}}])
        self.assertEqual(tools_condition({"messages": [msg]}), "tools")

    def test_condition_returns_end(self):
        self.assertEqual(tools_condition({"messages": [HumanMessage(content="hi")]}), END)

    def test_condition_empty_returns_end(self):
        self.assertEqual(tools_condition({"messages": []}), END)


class _FakeModel:
    def __init__(self, replies):
        self._replies = list(replies)
        self._steps = 0

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self._steps += 1
        return self._replies[self._steps - 1]


class ReactAgentTests(unittest.TestCase):
    def _tool_call(self, call_id="c1"):
        return AIMessage(content="", tool_calls=[
            {"name": "echo", "args": {"text": "hi"}, "id": call_id}
        ])

    def test_role_sequence(self):
        model = _FakeModel([self._tool_call(), AIMessage(content="done")])
        agent = create_react_agent(model, [echo])
        out = agent.invoke({"messages": [HumanMessage(content="hi")]})
        self.assertEqual([m.type for m in out["messages"]], ["human", "ai", "tool", "ai"])

    def test_prompt_string(self):
        model = _FakeModel([AIMessage(content="done")])
        agent = create_react_agent(model, [echo], prompt="you are a bot")
        out = agent.invoke({"messages": [HumanMessage(content="hi")]})
        self.assertEqual(out["messages"][-1].content, "done")

    def test_prompt_callable(self):
        received = {}

        def prompt(messages):
            received["n"] = len(messages)
            return f"system for {len(messages)}"

        model = _FakeModel([AIMessage(content="done")])
        agent = create_react_agent(model, [echo], prompt=prompt)
        agent.invoke({"messages": [HumanMessage(content="hi")]})
        self.assertEqual(received["n"], 1)

    def test_two_turn_with_checkpointer(self):
        class ProbeModel:
            def __init__(self):
                self.n = 0

            def bind_tools(self, tools):
                return self

            def invoke(self, messages):
                self.n += 1
                if self.n == 1:
                    return AIMessage(content="", tool_calls=[
                        {"name": "echo", "args": {"text": "hi"}, "id": "c1"}])
                return AIMessage(content="done")

        agent = create_react_agent(ProbeModel(), [echo], checkpointer=InMemorySaver())
        cfg = {"configurable": {"thread_id": "react1"}}
        r1 = agent.invoke({"messages": [HumanMessage(content="hi")]}, cfg)
        self.assertEqual([m.type for m in r1["messages"]], ["human", "ai", "tool", "ai"])
        r2 = agent.invoke({"messages": [HumanMessage(content="again")]}, cfg)
        self.assertEqual(len(r2["messages"]), 6)
        self.assertEqual([m.type for m in r2["messages"]][-2:], ["human", "ai"])

    def test_model_returning_non_ai_raises(self):
        model = _FakeModel([HumanMessage(content="wrong")])
        agent = create_react_agent(model, [echo])
        with self.assertRaises(TypeError):
            agent.invoke({"messages": [HumanMessage(content="hi")]})

    def test_agent_is_compiled_graph(self):
        model = _FakeModel([AIMessage(content="done")])
        agent = create_react_agent(model, [echo])
        self.assertIsInstance(agent, CompiledStateGraph)


class ErrorHierarchyTests(unittest.TestCase):
    def test_all_errors_inherit_langgraph_error(self):
        for exc in [LangGraphError, GraphRecursionError, InvalidUpdateError, EmptyChannelError,
                    EmptyInputError, GraphValueError, GraphInterrupt]:
            self.assertTrue(issubclass(exc, LangGraphError), exc.__name__)

    def test_graph_recursion_error_text(self):
        g = StateGraph(_RecState)
        g.add_node("a", lambda s: {"x": s["x"] + 1})
        g.add_edge(START, "a")
        g.add_edge("a", "a")
        compiled = g.compile()
        with self.assertRaises(GraphRecursionError) as ctx:
            compiled.invoke({"x": 0}, {"recursion_limit": 5})
        text = str(ctx.exception)
        self.assertIn("Recursion limit of 5 reached", text)
        self.assertIn("recursion_limit", text)

    def test_graph_value_error_is_value_error(self):
        self.assertTrue(issubclass(GraphValueError, ValueError))

    def test_graph_recursion_error_is_recursion_error(self):
        self.assertTrue(issubclass(GraphRecursionError, RecursionError))

    def test_add_messages_is_reducer(self):
        from mini_langgraph import HumanMessage as HM
        reducer = add_messages()
        self.assertEqual(callable(reducer), True)


class _RecState(TypedDict):
    x: int


if __name__ == "__main__":
    unittest.main()
