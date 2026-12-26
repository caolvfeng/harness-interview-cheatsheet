# -*- coding: utf-8 -*-
"""超步 BSP 语义与 stream_mode：values / updates / custom / debug / tasks，以及异步接口。"""
import asyncio
import operator
import unittest
from typing import Annotated, TypedDict

from mini_langgraph import (
    END,
    START,
    StateGraph,
    get_stream_writer,
)


class State(TypedDict):
    x: int
    log: Annotated[list, operator.add]


def _build():
    g = StateGraph(State)

    def a(_s):
        return {"log": ["a"]}

    def b(s):
        return {"x": s["x"] + 1, "log": ["b"]}

    g.add_node("a", a)
    g.add_node("b", b)
    g.add_edge(START, "a")
    g.add_edge("a", "b")
    g.add_edge("b", END)
    return g


class ValuesStreamTests(unittest.TestCase):
    def test_values_count_and_content(self):
        compiled = _build().compile()
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="values"))
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0], {"x": 0, "log": []})
        self.assertEqual(events[-1], {"x": 1, "log": ["a", "b"]})

    def test_updates_per_node_dict(self):
        compiled = _build().compile()
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="updates"))
        self.assertEqual(events, [{"a": {"log": ["a"]}}, {"b": {"x": 1, "log": ["b"]}}])


class CustomStreamTests(unittest.TestCase):
    def _writer_graph(self):
        g = StateGraph(State)

        def node(state):
            get_stream_writer()({"evt": state["x"]})
            return {"log": ["w"]}

        g.add_node("w", node)
        g.add_edge(START, "w")
        g.add_edge("w", END)
        return g

    def test_custom_events_emitted(self):
        compiled = self._writer_graph().compile()
        events = list(compiled.stream({"x": 5, "log": []}, stream_mode="custom"))
        self.assertEqual(events, [{"evt": 5}])

    def test_writer_is_noop_under_invoke(self):
        compiled = self._writer_graph().compile()
        out = compiled.invoke({"x": 5, "log": []})
        self.assertEqual(out["log"], ["w"])


class DebugStreamTests(unittest.TestCase):
    def test_debug_disabled_yields_nothing(self):
        compiled = _build().compile(debug=False)
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="debug"))
        self.assertEqual(events, [])

    def test_debug_task_event_shape(self):
        compiled = _build().compile(debug=True)
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="debug"))
        task_events = [e for e in events if e["type"] == "task"]
        self.assertTrue(task_events)
        first = task_events[0]
        self.assertIn("step", first)
        self.assertEqual(first["payload"]["name"], "a")
        self.assertIn("id", first["payload"])

    def test_debug_task_result_event_shape(self):
        compiled = _build().compile(debug=True)
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="debug"))
        result_events = [e for e in events if e["type"] == "task_result"]
        self.assertEqual(len(result_events), 2)
        self.assertEqual(result_events[0]["payload"]["result"], {"log": ["a"]})
        self.assertEqual(result_events[1]["step"], 1)


class TasksStreamTests(unittest.TestCase):
    def test_start_and_end_events(self):
        compiled = _build().compile()
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="tasks"))
        starts = [e for e in events if "input" in e]
        ends = [e for e in events if "result" in e]
        self.assertEqual(len(starts), 2)
        self.assertEqual(len(ends), 2)
        self.assertEqual(starts[0]["name"], "a")
        self.assertEqual(starts[0]["triggers"], ("branch:to:a",))
        self.assertEqual(ends[0]["result"], {"log": ["a"]})
        self.assertEqual(ends[0]["interrupts"], [])

    def test_task_ids_match(self):
        compiled = _build().compile()
        events = list(compiled.stream({"x": 0, "log": []}, stream_mode="tasks"))
        start_ids = {e["id"] for e in events if "input" in e}
        end_ids = {e["id"] for e in events if "result" in e}
        self.assertEqual(start_ids, end_ids)


class UnsupportedModeTests(unittest.TestCase):
    def test_messages_mode_raises(self):
        compiled = _build().compile()
        with self.assertRaises(ValueError):
            list(compiled.stream({"x": 0, "log": []}, stream_mode="messages"))

    def test_unknown_mode_raises(self):
        compiled = _build().compile()
        with self.assertRaises(ValueError):
            list(compiled.stream({"x": 0, "log": []}, stream_mode="weird"))


class AsyncTests(unittest.TestCase):
    def test_ainvoke_returns_result(self):
        compiled = _build().compile()
        out = asyncio.run(compiled.ainvoke({"x": 0, "log": []}))
        self.assertEqual(out["x"], 1)
        self.assertEqual(out["log"], ["a", "b"])

    def test_astream_yields_updates(self):
        compiled = _build().compile()

        async def collect():
            chunks = []
            async for ev in compiled.astream({"x": 0, "log": []}, stream_mode="updates"):
                chunks.append(ev)
            return chunks

        events = asyncio.run(collect())
        self.assertEqual(events, [{"a": {"log": ["a"]}}, {"b": {"x": 1, "log": ["b"]}}])


class BspTests(unittest.TestCase):
    def test_parallel_read_old_snapshot(self):
        seen = []
        g = StateGraph(State)

        def p1(s):
            seen.append(s["x"])
            return {"log": ["p1"]}

        def p2(s):
            seen.append(s["x"])
            return {"log": ["p2"]}

        g.add_node("p1", p1)
        g.add_node("p2", p2)
        g.add_edge(START, "p1")
        g.add_edge(START, "p2")
        g.add_edge("p1", END)
        g.add_edge("p2", END)
        g.compile().invoke({"x": 9, "log": []})
        self.assertEqual(seen, [9, 9])

    def test_next_step_sees_merged_values(self):
        captured = {}
        g = StateGraph(State)

        def p1(_s):
            return {"log": ["one"]}

        def p2(_s):
            return {"log": ["two"]}

        def join(s):
            captured["log"] = list(s.get("log", []))
            return {}

        g.add_node("p1", p1)
        g.add_node("p2", p2)
        g.add_node("join", join)
        g.add_edge(START, "p1")
        g.add_edge(START, "p2")
        g.add_edge(["p1", "p2"], "join")
        g.add_edge("join", END)
        g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(sorted(captured["log"]), ["one", "two"])


if __name__ == "__main__":
    unittest.main()
