"""InMemoryCheckpointer：put/get/history、id 递增、fork、update_state 与深拷贝契约。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.graph import END, START, InMemoryCheckpointer, StateGraph  # noqa: E402


class TestCheckpointerBasic(unittest.TestCase):
    def setUp(self):
        self.cp = InMemoryCheckpointer()

    def test_put_get_history_order(self):
        first = self.cp.put("t-1", {"v": 1}, next="n1", step=0)
        second = self.cp.put("t-1", {"v": 2}, next=None, step=1, parent_id=first.checkpoint_id)
        history = self.cp.history("t-1")
        self.assertEqual([c.checkpoint_id for c in history], [first.checkpoint_id, second.checkpoint_id])
        latest = self.cp.get("t-1")
        self.assertEqual(latest.checkpoint_id, second.checkpoint_id)
        by_id = self.cp.get("t-1", first.checkpoint_id)
        self.assertEqual(by_id.step, 0)

    def test_checkpoint_id_increments_monotonically(self):
        c1 = self.cp.put("t", {"a": 1}, next="x", step=0)
        c2 = self.cp.put("t", {"a": 2}, next="y", step=1)
        c3 = self.cp.put("other", {"a": 3}, next="z", step=0)
        self.assertEqual(c1.checkpoint_id, "cp-000001")
        self.assertEqual(c2.checkpoint_id, "cp-000002")
        self.assertEqual(c3.checkpoint_id, "cp-000003")

    def test_get_unknown_returns_none(self):
        self.assertIsNone(self.cp.get("missing"))
        self.assertIsNone(self.cp.get("t", "cp-999999"))
        self.assertEqual(self.cp.history("missing"), [])

    def test_fork_inherits_state_and_metadata_parent_unchanged(self):
        source = self.cp.put("t-src", {"messages": ["m1"], "n": 3}, next="agent", step=2, status="running")
        forked = self.cp.fork("t-src", source.checkpoint_id, "t-fork")
        self.assertEqual(forked.state["messages"], ["m1"])
        self.assertEqual(forked.state["n"], 3)
        self.assertEqual(forked.next, "agent")
        self.assertEqual(forked.parent_id, source.checkpoint_id)
        self.assertEqual(forked.metadata["forked_from"], f"t-src/{source.checkpoint_id}")

        parent = self.cp.get("t-src", source.checkpoint_id)
        self.assertEqual(parent.metadata, {})
        self.assertEqual(parent.state["n"], 3)
        self.assertEqual(len(self.cp.history("t-src")), 1)

    def test_state_is_deep_copy_mutation_isolation(self):
        stored_state = {"items": [1, 2], "meta": {"k": "v"}}
        self.cp.put("t", stored_state, next="x", step=0)
        fetched = self.cp.get("t")
        fetched.state["items"].append(99)
        fetched.state["meta"]["k"] = "tampered"

        again = self.cp.get("t")
        self.assertEqual(again.state["items"], [1, 2])
        self.assertEqual(again.state["meta"]["k"], "v")

    def test_fork_unknown_checkpoint_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.cp.fork("t", "cp-000001", "t-new")


class TestUpdateState(unittest.TestCase):
    def _graph_with_checkpointer(self):
        from mini_deerflow.graph import append_list

        cp = InMemoryCheckpointer()
        graph = StateGraph({"messages": append_list})
        graph.add_node("only", lambda state: {"messages": ["hi"]})
        graph.add_edge(START, "only")
        compiled = graph.compile(checkpointer=cp)
        return compiled, cp

    def test_update_state_writes_new_checkpoint(self):
        compiled, cp = self._graph_with_checkpointer()
        compiled.invoke({}, {"configurable": {"thread_id": "t1"}})
        base = cp.get("t1")
        self.assertIsNotNone(base)

        updated = compiled.update_state(
            {"configurable": {"thread_id": "t1"}},
            {"title": "手动标题", "messages": ["manual"]},
        )
        self.assertEqual(updated.parent_id, base.checkpoint_id)
        self.assertEqual(updated.state["title"], "手动标题")
        self.assertEqual(updated.step, base.step + 1)
        latest = cp.get("t1")
        self.assertEqual(latest.checkpoint_id, updated.checkpoint_id)
        self.assertEqual(latest.state["title"], "手动标题")

    def test_update_state_without_checkpointer_raises(self):
        graph = StateGraph()
        graph.add_node("n", lambda s: {})
        graph.add_edge(START, "n")
        compiled = graph.compile()
        with self.assertRaises(RuntimeError):
            compiled.update_state({"configurable": {"thread_id": "x"}}, {"a": 1})


if __name__ == "__main__":
    unittest.main()
