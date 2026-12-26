# -*- coding: utf-8 -*-
"""graph.py：StateGraph 声明、节点/边、条件边、并行与汇合、图视图、编译产物。"""
import operator
import unittest
from typing import Annotated, TypedDict

from mini_langgraph import (
    END,
    START,
    CompiledStateGraph,
    InMemoryStore,
    StateGraph,
)


class State(TypedDict):
    x: int
    log: Annotated[list, operator.add]


def _linear_builder():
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


class LinearGraphTests(unittest.TestCase):
    def test_linear_invoke(self):
        compiled = _linear_builder().compile()
        out = compiled.invoke({"x": 0, "log": []})
        self.assertEqual(out["x"], 1)
        self.assertEqual(out["log"], ["a", "b"])

    def test_add_sequence(self):
        g = StateGraph(State)

        def n1(_s):
            return {"log": ["n1"]}

        def n2(s):
            return {"x": s["x"] + 2, "log": ["n2"]}

        g.add_sequence([n1, n2])
        g.set_entry_point("n1")
        g.set_finish_point("n2")
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["x"], 2)
        self.assertEqual(out["log"], ["n1", "n2"])

    def test_set_entry_and_finish_point(self):
        g = StateGraph(State)

        def n1(_s):
            return {"log": ["n1"]}

        g.add_node("n1", n1)
        g.set_entry_point("n1")
        g.set_finish_point("n1")
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["log"], ["n1"])

    def test_repeated_invoke_is_idempotent(self):
        compiled = _linear_builder().compile()
        r1 = compiled.invoke({"x": 0, "log": []})
        r2 = compiled.invoke({"x": 0, "log": []})
        self.assertEqual(r1, r2)

    def test_isinstance_compiled(self):
        compiled = _linear_builder().compile()
        self.assertIsInstance(compiled, CompiledStateGraph)

    def test_node_names(self):
        compiled = _linear_builder().compile()
        self.assertEqual(compiled.node_names, ["a", "b"])

    def test_add_node_shortform_callable(self):
        g = StateGraph(State)

        def plain(_s):
            return {"log": ["plain"]}

        g.add_node(plain)
        g.add_edge(START, "plain")
        g.add_edge("plain", END)
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["log"], ["plain"])

    def test_duplicate_node_raises(self):
        g = StateGraph(State)
        g.add_node("a", lambda _s: {})
        with self.assertRaises(ValueError):
            g.add_node("a", lambda _s: {})


class ConditionalEdgeTests(unittest.TestCase):
    def _build(self, path, path_map):
        g = StateGraph(State)

        def a(_s):
            return {"log": ["a"]}

        def b(s):
            return {"log": ["b"]}

        g.add_node("a", a)
        g.add_node("b", b)
        g.add_edge(START, "a")
        g.add_conditional_edges("a", path, path_map)
        g.add_edge("b", END)
        return g

    def test_path_returns_node_key(self):
        def choose(s):
            return "b"

        g = self._build(choose, ["b"])
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["log"], ["a", "b"])

    def test_path_map_mapping(self):
        def choose(s):
            return "left"

        g = self._build(choose, {"left": "b"})
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["log"], ["a", "b"])

    def test_path_returns_end(self):
        g = StateGraph(State)

        def a(_s):
            return {"log": ["a"]}

        def choose(s):
            return END

        g.add_node("a", a)
        g.add_edge(START, "a")
        g.add_conditional_edges("a", choose, [END])
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["log"], ["a"])

    def test_path_unknown_key_not_in_map_raises(self):
        g = StateGraph(State)

        def a(_s):
            return {}

        def choose(s):
            return "nope"

        g.add_node("a", a)
        g.add_edge(START, "a")
        g.add_conditional_edges("a", choose, {"left": "a"})
        with self.assertRaises(Exception):
            g.compile().invoke({"x": 0, "log": []})


class ParallelAndJoinTests(unittest.TestCase):
    def test_parallel_nodes_read_same_snapshot(self):
        seen = []
        g = StateGraph(State)

        def p1(s):
            seen.append(("p1", s["x"]))
            return {"log": ["p1"]}

        def p2(s):
            seen.append(("p2", s["x"]))
            return {"log": ["p2"]}

        g.add_node("p1", p1)
        g.add_node("p2", p2)
        g.add_edge(START, "p1")
        g.add_edge(START, "p2")
        g.add_edge("p1", END)
        g.add_edge("p2", END)
        g.compile().invoke({"x": 7, "log": []})
        self.assertEqual({v for _, v in seen}, {7})

    def test_join_edge_waits_for_all(self):
        g = StateGraph(State)

        def p1(_s):
            return {"log": ["p1"]}

        def p2(_s):
            return {"log": ["p2"]}

        def c(s):
            return {"log": ["c"]}

        g.add_node("p1", p1)
        g.add_node("p2", p2)
        g.add_node("c", c)
        g.add_edge(START, "p1")
        g.add_edge(START, "p2")
        g.add_edge(["p1", "p2"], "c")
        g.add_edge("c", END)
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(out["log"], ["p1", "p2", "c"])

    def test_parallel_reducer_merge(self):
        g = StateGraph(State)

        def p1(_s):
            return {"log": ["one"]}

        def p2(_s):
            return {"log": ["two"]}

        g.add_node("p1", p1)
        g.add_node("p2", p2)
        g.add_edge(START, "p1")
        g.add_edge(START, "p2")
        g.add_edge("p1", END)
        g.add_edge("p2", END)
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertEqual(sorted(out["log"]), ["one", "two"])


class StateHandlingTests(unittest.TestCase):
    def test_unknown_update_key_ignored(self):
        g = StateGraph(State)

        def n1(_s):
            return {"log": ["n1"], "unknown": 999}

        g.add_node("n1", n1)
        g.add_edge(START, "n1")
        g.add_edge("n1", END)
        out = g.compile().invoke({"x": 0, "log": []})
        self.assertNotIn("unknown", out)

    def test_missing_input_key_does_not_error(self):
        g = StateGraph(State)

        def n1(s):
            return {"x": s["x"] + 1, "log": s.get("log", [])}

        g.add_node("n1", n1)
        g.add_edge(START, "n1")
        g.add_edge("n1", END)
        out = g.compile().invoke({"x": 3})
        self.assertEqual(out["x"], 4)

    def test_node_second_param_runtime(self):
        captured = {}
        g = StateGraph(State)

        def n1(state, runtime):
            captured["has_store"] = runtime.store is None
            return {"log": ["n1"]}

        g.add_node("n1", n1)
        g.add_edge(START, "n1")
        g.add_edge("n1", END)
        g.compile().invoke({"x": 0, "log": []})
        self.assertTrue(captured["has_store"])

    def test_node_second_param_runtime_with_store(self):
        captured = {}
        g = StateGraph(State)

        def n1(state, runtime):
            captured["store"] = runtime.store
            return {"log": ["n1"]}

        g.add_node("n1", n1)
        g.add_edge(START, "n1")
        g.add_edge("n1", END)
        store = InMemoryStore()
        g.compile(store=store).invoke({"x": 0, "log": []})
        self.assertIs(captured["store"], store)

    def test_node_second_param_config(self):
        captured = {}
        g = StateGraph(State)

        def n1(state, config):
            captured["config"] = config
            return {"log": ["n1"]}

        g.add_node("n1", n1)
        g.add_edge(START, "n1")
        g.add_edge("n1", END)
        g.compile().invoke({"x": 0, "log": []}, {"recursion_limit": 10})
        self.assertEqual(captured["config"]["recursion_limit"], 10)


class GraphViewTests(unittest.TestCase):
    def _view(self):
        return _linear_builder().compile().get_graph()

    def test_draw_ascii_contains_names_and_edges(self):
        ascii_txt = self._view().draw_ascii()
        self.assertIn("a", ascii_txt)
        self.assertIn("b", ascii_txt)
        self.assertIn("a -> b", ascii_txt)

    def test_draw_mermaid_contains_edges(self):
        mermaid = self._view().draw_mermaid()
        self.assertIn("graph TD;", mermaid)
        self.assertIn("a --> b;", mermaid)

    def test_view_nodes(self):
        view = self._view()
        self.assertEqual(view.nodes[0], START)
        self.assertEqual(view.nodes[-1], END)
        self.assertIn("a", view.nodes)


if __name__ == "__main__":
    unittest.main()
