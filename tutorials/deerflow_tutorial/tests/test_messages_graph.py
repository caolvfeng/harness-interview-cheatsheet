"""messages 归约器与 StateGraph 核心语义测试。

覆盖：add_messages 覆盖/追加、条件边与循环、自定义 reducer、recursion_limit、
节点返回类型校验、入口校验、interrupt/resume。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.graph import (  # noqa: E402
    END,
    START,
    StateGraph,
    append_list,
    merge_dict,
)
from mini_deerflow.messages import (  # noqa: E402
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
    add_messages,
)
from mini_deerflow.agent import sum_usage  # noqa: E402


class TestAddMessages(unittest.TestCase):
    def test_overwrite_append_and_order(self):
        left = [
            HumanMessage(content="first", id="h-1"),
            AIMessage(content="second", id="a-1"),
        ]
        merged = add_messages(left, [HumanMessage(content="first-revised", id="h-1")])
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0].content, "first-revised")
        self.assertIsInstance(merged[1], AIMessage)

        right = [AIMessage(content="b", id="a-1"), ToolMessage(content="c", tool_call_id="c-1")]
        merged2 = add_messages([HumanMessage(content="x")], right)
        self.assertEqual([m.content for m in merged2], ["x", "b", "c"])
        self.assertEqual(merged2[2].tool_call_id, "c-1")

        no_id = add_messages([HumanMessage(content="x")], [HumanMessage(content="y"), HumanMessage(content="z")])
        self.assertEqual([m.content for m in no_id], ["x", "y", "z"])


class TestReducers(unittest.TestCase):
    def test_reducer_functions(self):
        self.assertEqual(append_list([1, 2], [3]), [1, 2, 3])
        self.assertEqual(append_list([1], None), [1])
        merged = merge_dict({"a": 1, "b": 2}, {"b": 20, "c": 30})
        self.assertEqual(merged, {"a": 1, "b": 20, "c": 30})
        usage = sum_usage({"input_tokens": 10, "model_calls": 1}, {"output_tokens": 5, "model_calls": 1})
        self.assertEqual(usage["model_calls"], 2)
        self.assertEqual(usage["input_tokens"], 10)
        self.assertEqual(usage["output_tokens"], 5)


class TestGraphBasic(unittest.TestCase):
    def test_chain_runs_to_end(self):
        graph = StateGraph({"log": append_list})

        def n1(state):
            return {"log": ["n1"]}

        def n2(state):
            return {"log": ["n2"]}

        graph.add_node("n1", n1)
        graph.add_node("n2", n2)
        graph.add_edge(START, "n1")
        graph.add_edge("n1", "n2")
        result = graph.compile().invoke({})
        self.assertEqual(result["log"], ["n1", "n2"])

    def test_conditional_edge_routes_by_state(self):
        graph = StateGraph()

        def gate(state):
            return {}

        def router(state):
            return "b" if state.get("go_b") else END

        def node_b(state):
            return {"reached": "b"}

        graph.add_node("gate", gate)
        graph.add_node("b", node_b)
        graph.add_edge(START, "gate")
        graph.add_conditional_edges("gate", router, {"b": "b", END: END})
        compiled = graph.compile()

        self.assertEqual(compiled.invoke({"go_b": True})["reached"], "b")
        self.assertNotIn("reached", compiled.invoke({"go_b": False}))

    def test_loop_agent_tools_cycles(self):
        graph = StateGraph({"trace": append_list})
        calls = {"agent": 0}

        def agent(state):
            calls["agent"] += 1
            if calls["agent"] < 2:
                return {"trace": ["agent"], "need_tool": True}
            return {"trace": ["agent-done"], "need_tool": False}

        def tools(state):
            return {"trace": ["tools"]}

        def router(state):
            return "tools" if state.get("need_tool") else END

        graph.add_node("agent", agent)
        graph.add_node("tools", tools)
        graph.add_edge(START, "agent")
        graph.add_conditional_edges("agent", router, {"tools": "tools", END: END})
        graph.add_edge("tools", "agent")
        result = graph.compile().invoke({})
        self.assertEqual(result["trace"], ["agent", "tools", "agent-done"])
        self.assertEqual(calls["agent"], 2)

    def test_reducer_state_schema_merges(self):
        graph = StateGraph({"notes": append_list, "meta": merge_dict})

        def node(state):
            return {"notes": ["x"], "meta": {"k": "v"}}

        graph.add_node("n", node)
        graph.add_edge(START, "n")
        result = graph.compile().invoke({"notes": ["seed"], "meta": {"seed": True}})
        self.assertEqual(result["notes"], ["seed", "x"])
        self.assertEqual(result["meta"], {"seed": True, "k": "v"})


class TestGraphFailurePaths(unittest.TestCase):
    def test_recursion_limit_sets_error_without_graph_end(self):
        graph = StateGraph()

        def loop(state):
            return {"spin": state.get("spin", 0) + 1}

        def router(state):
            return "loop"

        graph.add_node("loop", loop)
        graph.add_edge(START, "loop")
        graph.add_conditional_edges("loop", router, {"loop": "loop"})
        compiled = graph.compile(recursion_limit=3)
        final = {}
        events = list(compiled.stream({}))
        for event in events:
            if event["event"] in ("graph_end", "graph_error"):
                final = event["state"]
        self.assertIn("__error__", final)
        self.assertTrue(final["__error__"].startswith("recursion_limit_exceeded"))
        self.assertFalse(any(e["event"] == "graph_end" and e.get("status") == "done" for e in events))

    def test_node_non_dict_return_raises_type_error(self):
        graph = StateGraph()

        def bad(state):
            return "not-a-dict"  # type: ignore[return-value]

        graph.add_node("bad", bad)
        graph.add_edge(START, "bad")
        with self.assertRaises(TypeError):
            graph.compile().invoke({})

    def test_entry_and_unknown_node_validation(self):
        graph = StateGraph()
        graph.add_node("n", lambda s: {})
        with self.assertRaises(ValueError):
            graph.compile()

        graph.add_edge(START, "ghost")
        with self.assertRaises(KeyError):
            graph.compile().invoke({})


class TestInterruptResume(unittest.TestCase):
    def test_interrupt_stops_at_current_node_then_resumes(self):
        from mini_deerflow.graph import InMemoryCheckpointer

        graph = StateGraph({"decisions": append_list})

        def gate(state):
            if state.get("approved"):
                return {"decisions": ["approved"]}
            return {"__interrupt__": {"reason": "approval_required", "pending": ["c1"]}}

        graph.add_node("gate", gate)
        graph.add_edge(START, "gate")
        compiled = graph.compile(checkpointer=InMemoryCheckpointer())

        interrupted = compiled.invoke({"approved": False}, {"configurable": {"thread_id": "t1"}})
        self.assertIn("__interrupt__", interrupted)

        cp = compiled.get_state({"configurable": {"thread_id": "t1"}})
        self.assertIsNotNone(cp)
        self.assertEqual(cp.next, "gate")
        self.assertEqual(cp.status, "interrupted")

        resumed = compiled.invoke(
            None,
            {"configurable": {"thread_id": "t1"}, "resume": {"approved": True}},
        )
        self.assertEqual(resumed["decisions"], ["approved"])
        self.assertNotIn("__interrupt__", resumed)


if __name__ == "__main__":
    unittest.main()
