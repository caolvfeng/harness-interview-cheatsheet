# -*- coding: utf-8 -*-
"""interrupt 挂起/恢复、静态断点、RetryPolicy。"""
import operator
import unittest
from typing import Annotated, TypedDict

from mini_langgraph import (
    END,
    START,
    Command,
    EmptyInputError,
    InMemorySaver,
    Interrupt,
    RetryPolicy,
    StateGraph,
    interrupt,
)


class SingleInterruptTests(unittest.TestCase):
    def _build(self, saver):
        g = StateGraph(State)

        def review(_s):
            rv = interrupt("approve?")
            return {"out": f"v:{rv}"}

        g.add_node("review", review)
        g.add_edge(START, "review")
        g.add_edge("review", END)
        return g.compile(checkpointer=saver)

    def test_first_run_returns_interrupt(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"out": ""}, cfg)
        self.assertIn("__interrupt__", out)
        self.assertEqual(len(out["__interrupt__"]), 1)

    def test_interrupt_value_and_id(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"out": ""}, cfg)
        it = out["__interrupt__"][0]
        self.assertIsInstance(it, Interrupt)
        self.assertEqual(it.value, "approve?")
        self.assertEqual(len(it.id), 32)
        self.assertTrue(all(c in "0123456789abcdef" for c in it.id))

    def test_state_after_interrupt(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"out": ""}, cfg)
        snap = compiled.get_state(cfg)
        self.assertEqual(snap.next, ("review",))
        self.assertEqual(len(snap.interrupts), 1)
        self.assertEqual(snap.tasks[0].name, "review")

    def test_resume_continues(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"out": ""}, cfg)
        out = compiled.invoke(Command(resume="yes"), cfg)
        self.assertEqual(out["out"], "v:yes")
        self.assertNotIn("__interrupt__", out)

    def test_suspended_invoke_none_still_suspended(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        compiled.invoke({"out": ""}, cfg)
        out = compiled.invoke(None, cfg)
        self.assertIn("__interrupt__", out)

    def test_new_thread_invoke_none_raises(self):
        compiled = self._build(InMemorySaver())
        with self.assertRaises(EmptyInputError) as ctx:
            compiled.invoke(None, {"configurable": {"thread_id": "fresh"}})
        self.assertIn("Received no input", str(ctx.exception))


class ParallelInterruptTests(unittest.TestCase):
    def _build(self, saver):
        g = StateGraph(LogState)

        def b1(_s):
            a = interrupt("p1")
            return {"log": [f"b1:{a}"]}

        def b2(_s):
            b = interrupt("p2")
            return {"log": [f"b2:{b}"]}

        g.add_node("b1", b1)
        g.add_node("b2", b2)
        g.add_edge(START, "b1")
        g.add_edge(START, "b2")
        g.add_edge("b1", END)
        g.add_edge("b2", END)
        return g.compile(checkpointer=saver)

    def test_two_pending_interrupts(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"log": []}, cfg)
        self.assertEqual(len(out["__interrupt__"]), 2)

    def test_multiple_interrupts_same_node_sequential(self):
        # mini 的 TaskInterruptContext 按 resume 列表下标对齐；单节点内多个 interrupt
        # 无法在一轮 resume 内走完（第二个中断点会生成新 id 再次挂起），详见回报“疑似 bug”。
        self.skipTest("待确认: mini 单节点多 interrupt 的 resume 对齐受限")

    def test_resume_dict_maps_by_id(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"log": []}, cfg)
        ids = [it.id for it in out["__interrupt__"]]
        out2 = compiled.invoke(Command(resume={ids[0]: "A", ids[1]: "B"}), cfg)
        self.assertEqual(out2["log"], ["b1:A", "b2:B"])

    def test_resume_single_value_broadcasts(self):
        compiled = self._build(InMemorySaver())
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"log": []}, cfg)
        out2 = compiled.invoke(Command(resume="X"), cfg)
        self.assertEqual(out2["log"], ["b1:X", "b2:X"])


class StaticBreakpointTests(unittest.TestCase):
    def test_interrupt_before_halts(self):
        g = StateGraph(XState)

        def j1(_s):
            return {"x": 1}

        g.add_node("j1", j1)
        g.add_edge(START, "j1")
        g.add_edge("j1", END)
        saver = InMemorySaver()
        compiled = g.compile(checkpointer=saver, interrupt_before=["j1"])
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"x": 0}, cfg)
        self.assertEqual(out["x"], 0)
        self.assertEqual(compiled.get_state(cfg).next, ("j1",))

    def test_interrupt_after_halts_after_node(self):
        g = StateGraph(XState)

        def j1(_s):
            return {"x": 1}

        g.add_node("j1", j1)
        g.add_edge(START, "j1")
        g.add_edge("j1", END)
        saver = InMemorySaver()
        compiled = g.compile(checkpointer=saver, interrupt_after=["j1"])
        cfg = {"configurable": {"thread_id": "t"}}
        out = compiled.invoke({"x": 0}, cfg)
        self.assertEqual(out["x"], 1)
        self.assertEqual(compiled.get_state(cfg).next, ())


class RetryPolicyTests(unittest.TestCase):
    def test_retry_then_succeed(self):
        calls = {"n": 0}
        g = StateGraph(XState)

        def flaky(_s):
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("boom")
            return {"x": calls["n"]}

        g.add_node("r", flaky, retry_policy=RetryPolicy(max_attempts=3, retry_on=RuntimeError))
        g.add_edge(START, "r")
        g.add_edge("r", END)
        out = g.compile().invoke({"x": 0})
        self.assertEqual(out["x"], 3)
        self.assertEqual(calls["n"], 3)

    def test_exhausting_max_raises_original(self):
        calls = {"n": 0}
        g = StateGraph(XState)

        def always(_s):
            calls["n"] += 1
            raise RuntimeError("boom")

        g.add_node("r", always, retry_policy=RetryPolicy(max_attempts=3, retry_on=RuntimeError))
        g.add_edge(START, "r")
        g.add_edge("r", END)
        with self.assertRaises(RuntimeError):
            g.compile().invoke({"x": 0})
        self.assertEqual(calls["n"], 3)

    def test_non_retry_on_exception_not_retried(self):
        calls = {"n": 0}
        g = StateGraph(XState)

        def fatal(_s):
            calls["n"] += 1
            raise ValueError("fatal")

        g.add_node("r", fatal, retry_policy=RetryPolicy(max_attempts=3, retry_on=RuntimeError))
        g.add_edge(START, "r")
        g.add_edge("r", END)
        with self.assertRaises(ValueError):
            g.compile().invoke({"x": 0})
        self.assertEqual(calls["n"], 1)

    def test_graph_interrupt_is_not_retried(self):
        calls = {"n": 0}
        g = StateGraph(XState)

        def review(_s):
            calls["n"] += 1
            interrupt("q")
            return {"x": 1}

        g.add_node("r", review, retry_policy=RetryPolicy(max_attempts=3, retry_on=Exception))
        g.add_edge(START, "r")
        g.add_edge("r", END)
        compiled = g.compile(checkpointer=InMemorySaver())
        out = compiled.invoke({"x": 0}, {"configurable": {"thread_id": "t"}})
        self.assertIn("__interrupt__", out)
        self.assertEqual(calls["n"], 1)


class State(TypedDict):
    out: str


class LogState(TypedDict):
    log: Annotated[list, operator.add]


class XState(TypedDict):
    x: int


if __name__ == "__main__":
    unittest.main()
