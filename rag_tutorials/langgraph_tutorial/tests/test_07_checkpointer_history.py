# -*- coding: utf-8 -*-
"""InMemorySaver：持久化、线程隔离、状态快照、历史、update_state。"""
import operator
import unittest
from typing import Annotated, TypedDict

from mini_langgraph import (
    END,
    START,
    CheckpointTuple,
    InMemorySaver,
    InvalidUpdateError,
    StateGraph,
)


class State(TypedDict):
    x: int
    log: Annotated[list, operator.add]


def _build(saver=None):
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
    return g.compile(checkpointer=saver) if saver else g.compile()


class AccumulationTests(unittest.TestCase):
    def test_same_thread_accumulates(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t1"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        out = compiled.invoke({"x": 5, "log": []}, cfg)
        self.assertEqual(out["log"], ["a", "b", "a", "b"])

    def test_different_thread_is_isolated(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        compiled.invoke({"x": 0, "log": []}, {"configurable": {"thread_id": "t1"}})
        out = compiled.invoke({"x": 0, "log": []}, {"configurable": {"thread_id": "t2"}})
        self.assertEqual(out["log"], ["a", "b"])

    def test_no_checkpointer_does_not_accumulate(self):
        compiled = _build()
        compiled.invoke({"x": 0, "log": []})
        out = compiled.invoke({"x": 5, "log": []})
        self.assertEqual(out["x"], 6)
        self.assertEqual(out["log"], ["a", "b"])


class GetStateTests(unittest.TestCase):
    def _run(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        return compiled, cfg

    def test_get_state_final(self):
        compiled, cfg = self._run()
        snap = compiled.get_state(cfg)
        self.assertEqual(snap.values, {"x": 1, "log": ["a", "b"]})
        self.assertEqual(snap.next, ())

    def test_get_state_metadata(self):
        compiled, cfg = self._run()
        snap = compiled.get_state(cfg)
        self.assertEqual(snap.metadata["source"], "loop")
        self.assertEqual(snap.metadata["step"], 1)

    def test_fresh_thread_state_is_empty(self):
        compiled, cfg = self._run()
        snap = compiled.get_state({"configurable": {"thread_id": "nope"}})
        self.assertEqual(snap.values, {})
        self.assertEqual(snap.next, ())
        self.assertIsNone(snap.metadata)

    def test_get_state_tasks_are_pregel_tasks(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        snap = compiled.get_state(cfg)
        self.assertEqual(snap.tasks, ())


class HistoryTests(unittest.TestCase):
    def test_history_order_is_newest_first(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        history = list(compiled.get_state_history(cfg))
        self.assertEqual([h.metadata["step"] for h in history], [1, 0, -1])

    def test_input_checkpoint(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        history = list(compiled.get_state_history(cfg))
        inp = [h for h in history if h.metadata["source"] == "input"][0]
        self.assertEqual(inp.metadata["step"], -1)
        self.assertEqual(inp.next, ("a",))
        self.assertEqual(inp.values, {"x": 0, "log": []})

    def test_history_filter_by_source(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        history = list(compiled.get_state_history(cfg, filter={"source": "input"}))
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].metadata["source"], "input")

    def test_replay_old_checkpoint(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        history = list(compiled.get_state_history(cfg))
        step0 = [h for h in history if h.metadata["step"] == 0][0]
        self.assertEqual(step0.next, ("b",))
        out = compiled.invoke(None, step0.config)
        self.assertEqual(out["x"], 1)
        self.assertEqual(out["log"], ["a", "b"])


class UpdateStateTests(unittest.TestCase):
    def test_update_state_returns_config(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 1, "log": []}, cfg)
        new_cfg = compiled.update_state(cfg, {"x": 5}, as_node="a")
        self.assertIn("checkpoint_id", new_cfg["configurable"])
        self.assertTrue(new_cfg["configurable"]["checkpoint_id"].startswith("ckpt-"))

    def test_update_state_next_recomputed(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 1, "log": []}, cfg)
        new_cfg = compiled.update_state(cfg, {"x": 5}, as_node="a")
        snap = compiled.get_state(new_cfg)
        self.assertEqual(snap.values, {"x": 5, "log": ["a", "b"]})
        self.assertEqual(snap.next, ("b",))

    def test_update_state_then_continue(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 1, "log": []}, cfg)
        new_cfg = compiled.update_state(cfg, {"x": 5}, as_node="a")
        out = compiled.invoke(None, new_cfg)
        self.assertEqual(out["x"], 6)
        self.assertEqual(out["log"], ["a", "b", "b"])

    def test_update_state_without_as_node_keeps_pending(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 1, "log": []}, cfg)
        new_cfg = compiled.update_state(cfg, {"x": 7})
        snap = compiled.get_state(new_cfg)
        self.assertEqual(snap.values["x"], 7)


class SaverDirectTests(unittest.TestCase):
    def test_get_tuple(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        tup = saver.get_tuple(cfg)
        self.assertIsInstance(tup, CheckpointTuple)
        self.assertIn("checkpoint_id", tup.config["configurable"])
        self.assertEqual(tup.metadata["source"], "loop")

    def test_list_newest_first(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        ids = [t.checkpoint["id"] for t in saver.list(cfg)]
        self.assertEqual(len(ids), 3)
        self.assertEqual(ids[0], "ckpt-0003")

    def test_checkpoint_id_format(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        tup = saver.get_tuple(cfg)
        self.assertRegex(tup.checkpoint["id"], r"^ckpt-\d{4}$")

    def test_checkpoint_count_after_invoke(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        self.assertEqual(len(list(saver.list(cfg))), 3)
        compiled.invoke({"x": 1, "log": []}, cfg)
        self.assertEqual(len(list(saver.list(cfg))), 6)

    def test_delete_thread(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        saver.delete_thread("t")
        self.assertIsNone(saver.get_tuple(cfg))

    def test_checkpoint_tuple_fields(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        tup = saver.get_tuple(cfg)
        self.assertIsInstance(tup.checkpoint, dict)
        self.assertIsInstance(tup.metadata, dict)
        self.assertIsInstance(tup.pending_writes, list)

    def test_missing_thread_get_tuple_none(self):
        saver = InMemorySaver()
        self.assertIsNone(saver.get_tuple({"configurable": {"thread_id": "nope"}}))


class NoCheckpointerAndErrorTests(unittest.TestCase):
    def test_get_state_without_saver_raises(self):
        compiled = _build()
        with self.assertRaises(ValueError):
            compiled.get_state({"configurable": {"thread_id": "t"}})

    def test_history_without_saver_raises(self):
        compiled = _build()
        with self.assertRaises(ValueError):
            list(compiled.get_state_history({"configurable": {"thread_id": "t"}}))

    def test_update_state_without_saver_raises(self):
        compiled = _build()
        with self.assertRaises(ValueError):
            compiled.update_state({"configurable": {"thread_id": "t"}}, {"x": 1})

    def test_saver_requires_thread_id(self):
        saver = InMemorySaver()
        with self.assertRaises(ValueError):
            saver.put({"configurable": {}}, {}, {}, {})

    def test_update_state_unknown_node_raises(self):
        saver = InMemorySaver()
        compiled = _build(saver)
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"x": 0, "log": []}, cfg)
        with self.assertRaises(InvalidUpdateError):
            compiled.update_state(cfg, {"x": 1}, as_node="missing")


if __name__ == "__main__":
    unittest.main()
