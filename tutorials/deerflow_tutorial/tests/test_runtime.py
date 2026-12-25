"""运行生命周期、事件存储连续性与 SSE 桥接契约。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.runtime import (  # noqa: E402
    InMemoryRunEventStore,
    RunEvent,
    RunManager,
    RunStatus,
    StreamBridge,
)


class TestRunManager(unittest.TestCase):
    def test_success_run_completes_with_events(self):
        manager = RunManager()
        record = manager.run_sync("t1", "input", lambda ctx: "hello")
        self.assertEqual(record.status, RunStatus.COMPLETED)
        self.assertEqual(record.output, "hello")
        types = manager.types(record.run_id) if hasattr(manager, "types") else [e.type for e in manager.events(record.run_id)]
        self.assertIn("run.created", types)
        self.assertIn("run.started", types)
        self.assertIn("run.finished", types)

    def test_failed_run_records_runner_error(self):
        def boom(ctx):
            raise RuntimeError("x")

        manager = RunManager()
        record = manager.run_sync("t1", "input", boom)
        self.assertEqual(record.status, RunStatus.FAILED)
        self.assertEqual(record.error["code"], "runner_error")
        self.assertIn("RuntimeError", record.error["message"])

    def test_cancel_before_execute_does_not_run_runner(self):
        manager = RunManager()
        record = manager.create_run("t1", "input")
        self.assertTrue(manager.cancel(record.run_id))
        calls = []

        def runner(ctx):
            calls.append(1)
            return "should-not-run"

        executed = manager.execute(record.run_id, runner)
        self.assertEqual(executed.status, RunStatus.CANCELLED)
        self.assertEqual(calls, [])

    def test_cancel_during_execution_observed_by_runner(self):
        manager = RunManager()
        record = manager.create_run("t1", "input")

        def runner(ctx):
            manager.cancel(record.run_id)
            return "x"

        executed = manager.execute(record.run_id, runner)
        self.assertEqual(executed.status, RunStatus.CANCELLED)
        self.assertIsNotNone(executed.error)

    def test_event_seq_continuous_and_after_seq(self):
        store = InMemoryRunEventStore()
        manager = RunManager(store=store)
        record = manager.run_sync("t1", "input", lambda ctx: "ok")
        events = manager.events(record.run_id)
        self.assertEqual([e.seq for e in events], list(range(1, len(events) + 1)))
        after = manager.events(record.run_id, after_seq=events[0].seq)
        self.assertTrue(all(e.seq > events[0].seq for e in after))
        self.assertEqual(len(after), len(events) - 1)

    def test_non_continuous_seq_rejected(self):
        store = InMemoryRunEventStore()
        store.append(RunEvent(seq=1, run_id="r1", thread_id="t", type="a"))
        with self.assertRaises(ValueError):
            store.append(RunEvent(seq=3, run_id="r1", thread_id="t", type="b"))


class TestStreamBridge(unittest.TestCase):
    def _manager_with_events(self):
        manager = RunManager()
        record = manager.run_sync("t1", "input", lambda ctx: "ok")
        return manager, record.run_id

    def test_frame_format_and_parse_roundtrip(self):
        manager, run_id = self._manager_with_events()
        bridge = StreamBridge(manager)
        frames = bridge.stream(run_id)
        self.assertTrue(frames)
        text = "".join(frames)
        parsed = bridge.parse_frames(text)
        self.assertEqual(len(parsed), len(frames))
        self.assertEqual(parsed[0]["id"], 1)
        self.assertIn("data", parsed[0])

    def test_last_event_id_takes_priority_over_after_seq(self):
        manager, run_id = self._manager_with_events()
        bridge = StreamBridge(manager)
        total = len(manager.events(run_id))
        # Last-Event-ID 优先：游标取 max(after_seq, last_event_id)
        frames = bridge.stream(run_id, after_seq=1, last_event_id=str(total))
        self.assertEqual(frames, [])
        frames2 = bridge.stream(run_id, after_seq=total, last_event_id="1")
        self.assertEqual(frames2, [])
        frames3 = bridge.stream(run_id, after_seq=1)
        self.assertEqual(len(frames3), total - 1)

    def test_limit_truncates_frames(self):
        manager, run_id = self._manager_with_events()
        bridge = StreamBridge(manager)
        frames = bridge.stream(run_id, limit=2)
        self.assertEqual(len(frames), 2)

    def test_values_snapshot_keeps_latest_three(self):
        manager, run_id = self._manager_with_events()
        bridge = StreamBridge(manager, max_values_snapshots=3)
        for i in range(4):
            bridge.publish_values(run_id, {"i": i}, namespace="sub")
        snapshots = bridge.values_snapshots(run_id)
        self.assertEqual(len(snapshots), 3)
        self.assertEqual(snapshots[-1]["values"]["i"], 3)
        self.assertEqual(snapshots[0]["values"]["i"], 1)

    def test_namespace_retained_in_payload(self):
        manager = RunManager()
        record = manager.create_run("t1", "input")
        manager.emit(record.run_id, "subagent.created", {"execution_id": "sa-1"}, namespace="subagents")
        bridge = StreamBridge(manager)
        frames = bridge.stream(record.run_id)
        parsed = bridge.parse_frames("".join(frames))
        sub = next(p for p in parsed if p["data"]["type"] == "subagent.created")
        self.assertEqual(sub["data"]["namespace"], "subagents")


if __name__ == "__main__":
    unittest.main()
