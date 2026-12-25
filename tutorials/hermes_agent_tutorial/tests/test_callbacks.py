"""tests/test_callbacks.py —— 8 类回调总线、事件流录制与时间戳。"""
from __future__ import annotations

import unittest

from mini_hermes.callbacks import CALLBACK_KINDS, CallbackBus


class TestCallbackBus(unittest.TestCase):
    def test_register_and_emit(self):
        bus = CallbackBus()
        seen = []
        bus.on("step", lambda payload: seen.append(payload))
        bus.emit("step", {"n": 1})
        self.assertEqual(seen, [{"n": 1}])

    def test_bind_multiple(self):
        bus = CallbackBus()
        step = []
        think = []
        bus.bind(step=lambda p: step.append(p), thinking=lambda p: think.append(p))
        bus.emit("step", "s")
        bus.emit("thinking", "t")
        self.assertEqual(step, ["s"])
        self.assertEqual(think, ["t"])

    def test_unknown_kind_raises(self):
        bus = CallbackBus()
        with self.assertRaises(ValueError):
            bus.on("bogus", lambda p: None)

    def test_events_recorded_by_kind(self):
        bus = CallbackBus()
        bus.emit("tool_progress", "p1")
        bus.emit("step", "s1")
        bus.emit("tool_progress", "p2")
        kinds = [e["kind"] for e in bus.of_kind("tool_progress")]
        self.assertEqual(kinds, ["tool_progress", "tool_progress"])

    def test_clock_advance(self):
        bus = CallbackBus()
        bus.emit("step", "a", advance_ms=10)
        bus.emit("step", "b", advance_ms=5)
        self.assertEqual(bus.events[0]["t_ms"], 10)
        self.assertEqual(bus.events[1]["t_ms"], 15)

    def test_timeline_strings(self):
        bus = CallbackBus()
        bus.emit("status", "busy")
        line = bus.timeline()[0]
        self.assertIn("status", line)
        self.assertIn("busy", line)

    def test_callback_kinds_coverage(self):
        self.assertEqual(len(CALLBACK_KINDS), 8)
        for k in ("tool_progress", "thinking", "reasoning", "clarify", "step",
                  "stream_delta", "tool_generated", "status"):
            self.assertIn(k, CALLBACK_KINDS)


if __name__ == "__main__":
    unittest.main()
