# -*- coding: utf-8 -*-
"""Command 跳转与 Send 动态扇出。"""
import operator
import unittest
from typing import Annotated, TypedDict

from mini_langgraph import (
    END,
    START,
    Command,
    InvalidUpdateError,
    Send,
    StateGraph,
)


class State(TypedDict):
    items: Annotated[list, operator.add]
    q: str


class CommandGotoTests(unittest.TestCase):
    def test_command_goto_replaces_normal_edge(self):
        g = StateGraph(_CmdState)

        def a(_s):
            return {"log": ["a"]}

        def b(s):
            return Command(update={"log": ["b"]}, goto="fix")

        def fix(_s):
            return {"log": ["fix"]}

        g.add_node("a", a)
        g.add_node("b", b)
        g.add_node("fix", fix)
        g.add_edge(START, "a")
        g.add_edge("a", "b")
        g.add_edge("b", END)
        g.add_edge("fix", END)
        out = g.compile().invoke({"log": []})
        self.assertEqual(out["log"], ["a", "b", "fix"])

    def test_command_goto_multiple_targets(self):
        g = StateGraph(_CmdState)

        def a(_s):
            return {"log": ["a"]}

        def b(s):
            return Command(update={"log": ["b"]}, goto=["x", "y"])

        def x(_s):
            return {"log": ["x"]}

        def y(_s):
            return {"log": ["y"]}

        g.add_node("a", a)
        g.add_node("b", b)
        g.add_node("x", x)
        g.add_node("y", y)
        g.add_edge(START, "a")
        g.add_edge("a", "b")
        g.add_edge("x", END)
        g.add_edge("y", END)
        out = g.compile().invoke({"log": []})
        self.assertEqual(sorted(out["log"]), ["a", "b", "x", "y"])

    def test_command_update_must_be_dict(self):
        g = StateGraph(_CmdState)

        def bad(_s):
            return Command(update="not-a-dict", goto="a")

        g.add_node("bad", bad)
        g.add_edge(START, "bad")
        with self.assertRaises(InvalidUpdateError):
            g.compile().invoke({"log": []})

    def test_command_graph_field_recorded(self):
        cmd = Command(graph="other", update={"x": 1})
        self.assertEqual(cmd.graph, "other")

    def test_command_goto_unknown_target_raises(self):
        g = StateGraph(_CmdState)

        def bad(_s):
            return Command(goto="missing")

        g.add_node("bad", bad)
        g.add_edge(START, "bad")
        with self.assertRaises(InvalidUpdateError):
            g.compile().invoke({"log": []})


class _CmdState(TypedDict):
    log: Annotated[list, operator.add]


class SendFanoutTests(unittest.TestCase):
    def _build(self):
        g = StateGraph(State)

        def work(arg):
            return {"items": [arg["tag"]]}

        g.add_node("work", work)
        g.add_edge("work", END)
        return g

    def test_conditional_returns_send_list(self):
        g = self._build()

        def fan(s):
            return [Send("work", {"tag": "a"}), Send("work", {"tag": "b"})]

        g.add_conditional_edges(START, fan, ["work"])
        out = g.compile().invoke({"q": "x", "items": []})
        self.assertEqual(out["items"], ["a", "b"])

    def test_send_carries_independent_input(self):
        captured = []
        g = StateGraph(State)

        def work(arg):
            captured.append(dict(arg))
            return {"items": [arg["tag"]]}

        g.add_node("work", work)
        g.add_edge("work", END)

        def fan(s):
            return [Send("work", {"tag": "a"}), Send("work", {"tag": "b"})]

        g.add_conditional_edges(START, fan, ["work"])
        g.compile().invoke({"q": "x", "items": []})
        self.assertEqual([c["tag"] for c in captured], ["a", "b"])

    def test_send_task_ids(self):
        g = self._build()

        def fan(s):
            return [Send("work", {"tag": "a"}), Send("work", {"tag": "b"})]

        g.add_conditional_edges(START, fan, ["work"])
        compiled = g.compile()
        events = list(compiled.stream({"q": "x", "items": []}, stream_mode="tasks"))
        ids = [e["id"] for e in events if "input" in e]
        self.assertEqual(ids, ["send-001", "send-002"])

    def test_updates_one_per_send(self):
        g = self._build()

        def fan(s):
            return [Send("work", {"tag": "a"}), Send("work", {"tag": "b"})]

        g.add_conditional_edges(START, fan, ["work"])
        events = list(g.compile().stream({"q": "x", "items": []}, stream_mode="updates"))
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0], {"work": {"items": ["a"]}})
        self.assertEqual(events[1], {"work": {"items": ["b"]}})

    def test_reducer_merges_send_outputs(self):
        g = self._build()

        def fan(s):
            return [Send("work", {"tag": t}) for t in ["a", "b", "c"]]

        g.add_conditional_edges(START, fan, ["work"])
        out = g.compile().invoke({"q": "x", "items": []})
        self.assertEqual(out["items"], ["a", "b", "c"])

    def test_node_returning_send_list_raises(self):
        g = StateGraph(State)

        def bad(_s):
            return [Send("work", {"tag": "a"})]

        g.add_node("bad", bad)
        g.add_edge(START, "bad")
        with self.assertRaises(InvalidUpdateError) as ctx:
            g.compile().invoke({"q": "x", "items": []})
        self.assertIn("Expected dict", str(ctx.exception))

    def test_empty_send_list_ends_graph(self):
        g = StateGraph(State)

        def keep(_s):
            return {"items": ["keep"]}

        def fan(s):
            return []

        g.add_node("keep", keep)
        g.add_conditional_edges(START, fan, [])
        out = g.compile().invoke({"q": "x", "items": []})
        self.assertEqual(out["items"], [])


if __name__ == "__main__":
    unittest.main()
