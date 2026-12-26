# -*- coding: utf-8 -*-
"""types.py：Send / Command / Interrupt / RetryPolicy / PregelTask / StateSnapshot / interrupt 上下文。"""
import unittest

from mini_langgraph import (
    Command,
    GraphInterrupt,
    Interrupt,
    PregelTask,
    RetryPolicy,
    Send,
    StateSnapshot,
    interrupt,
)
from mini_langgraph.types import (
    _NO_RESUME,
    TaskInterruptContext,
    reset_interrupt_context,
    set_interrupt_context,
)


class SendTests(unittest.TestCase):
    def test_node_and_arg(self):
        s = Send("worker", {"k": 1})
        self.assertEqual(s.node, "worker")
        self.assertEqual(s.arg, {"k": 1})


class CommandTests(unittest.TestCase):
    def test_defaults(self):
        c = Command()
        self.assertIsNone(c.update)
        self.assertIsNone(c.graph)
        self.assertEqual(c.goto, ())
        self.assertIs(c.resume, _NO_RESUME)

    def test_fields_assigned(self):
        c = Command(graph="g", update={"x": 1}, resume=5, goto="left")
        self.assertEqual(c.graph, "g")
        self.assertEqual(c.update, {"x": 1})
        self.assertEqual(c.resume, 5)
        self.assertEqual(c.goto, "left")

    def test_repr_includes_update_and_goto(self):
        c = Command(update={"x": 1}, goto="left")
        self.assertIn("update={'x': 1}", repr(c))
        self.assertIn("goto='left'", repr(c))

    def test_resume_sentinel_distinct_from_none(self):
        c = Command(resume=None)
        self.assertIsNot(c.resume, _NO_RESUME)
        self.assertIsNone(c.resume)


class InterruptTests(unittest.TestCase):
    def test_value_and_id(self):
        it = Interrupt(value={"v": 1})
        self.assertEqual(it.value, {"v": 1})
        self.assertEqual(len(it.id), 32)
        self.assertIsNone(it.response_schema)

    def test_id_is_hex(self):
        it = Interrupt(value="x")
        self.assertTrue(all(c in "0123456789abcdef" for c in it.id))


class RetryPolicyTests(unittest.TestCase):
    def test_defaults(self):
        p = RetryPolicy()
        self.assertEqual(p.max_attempts, 3)
        self.assertIs(p.retry_on, Exception)

    def test_custom(self):
        p = RetryPolicy(max_attempts=5, retry_on=RuntimeError)
        self.assertEqual(p.max_attempts, 5)
        self.assertIs(p.retry_on, RuntimeError)


class PregelTaskTests(unittest.TestCase):
    def test_defaults(self):
        t = PregelTask(id="task-001", name="a")
        self.assertEqual(t.path, ())
        self.assertIsNone(t.error)
        self.assertEqual(t.interrupts, ())
        self.assertIsNone(t.state)
        self.assertIsNone(t.result)

    def test_fields(self):
        it = Interrupt(value="x", id="abc")
        t = PregelTask(id="task-002", name="b", path=("p", "b"), interrupts=(it,))
        self.assertEqual(t.name, "b")
        self.assertEqual(t.interrupts, (it,))


class StateSnapshotTests(unittest.TestCase):
    def test_defaults(self):
        s = StateSnapshot(values={"x": 1})
        self.assertEqual(s.values, {"x": 1})
        self.assertEqual(s.next, ())
        self.assertEqual(s.config, {})
        self.assertIsNone(s.metadata)
        self.assertIsNone(s.created_at)
        self.assertIsNone(s.parent_config)
        self.assertEqual(s.tasks, ())
        self.assertEqual(s.interrupts, ())

    def test_fields(self):
        s = StateSnapshot(values={}, next=("a",), config={"configurable": {"thread_id": "t"}})
        self.assertEqual(s.next, ("a",))


class InterruptContextTests(unittest.TestCase):
    def test_interrupt_outside_context_raises_runtime(self):
        # mini 实现：脱离图节点调用 interrupt() 抛 RuntimeError（非 GraphInterrupt）
        with self.assertRaises(RuntimeError):
            interrupt("q")

    def test_context_returns_resume_values_in_order(self):
        ctx = TaskInterruptContext(resume_values=["A", "B"])
        self.assertEqual(ctx.interrupt("q1"), "A")
        self.assertEqual(ctx.interrupt("q2"), "B")

    def test_context_exhausted_raises_graph_interrupt(self):
        ctx = TaskInterruptContext(resume_values=["A"])
        self.assertEqual(ctx.interrupt("q1"), "A")
        with self.assertRaises(GraphInterrupt) as ctx_exc:
            ctx.interrupt("q2")
        self.assertIsInstance(ctx_exc.exception.interrupt, Interrupt)

    def test_context_pending_collects_interrupts(self):
        ctx = TaskInterruptContext()
        with self.assertRaises(GraphInterrupt):
            ctx.interrupt("first")
        with self.assertRaises(GraphInterrupt):
            ctx.interrupt("second")
        self.assertEqual([it.value for it in ctx.pending], ["first", "second"])

    def test_context_with_interrupt_ids(self):
        ctx = TaskInterruptContext(resume_values=[], interrupt_ids=["fixed-id"])
        with self.assertRaises(GraphInterrupt) as ctx_exc:
            ctx.interrupt("q")
        self.assertEqual(ctx_exc.exception.interrupt.id, "fixed-id")

    def test_set_and_reset_context(self):
        ctx = TaskInterruptContext(resume_values=["ok"])
        token = set_interrupt_context(ctx)
        try:
            self.assertEqual(interrupt("q"), "ok")
        finally:
            reset_interrupt_context(token)
        with self.assertRaises(RuntimeError):
            interrupt("q")


if __name__ == "__main__":
    unittest.main()
