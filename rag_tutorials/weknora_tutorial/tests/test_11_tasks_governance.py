# -*- coding: utf-8 -*-
"""tasks.py 任务队列与五阶段摄取；governance.py 审计 / Trace / 用量 / Langfuse 导出。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import MemoryStore, TaskQueue, governance, run_ingest, tasks  # noqa: E402
from mini_weknora.entities import TaskStage  # noqa: E402
from mini_weknora.errors import NotFoundError, ValidationError  # noqa: E402


class TestStages(unittest.TestCase):
    def test_stages_exact(self) -> None:
        self.assertEqual(
            tasks.STAGES,
            ("parse", "chunk", "embed", "index", "publish"),
        )
        self.assertEqual(tuple(s.value for s in TaskStage), tasks.STAGES)


class TestTaskQueue(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = {"v": 0}
        self.queue = TaskQueue(max_retry=2, lease_seconds=60, clock=lambda: self.clock["v"])

    def test_enqueue_fields(self) -> None:
        tid = self.queue.enqueue("ingest", {"doc": "a.md"}, priority=3)
        task = self.queue._tasks[tid]
        self.assertEqual(task["type"], "ingest")
        self.assertEqual(task["status"], "pending")
        self.assertEqual(task["retry"], 0)
        self.assertEqual(task["priority"], 3)
        self.assertEqual(task["leased_by"], "")

    def test_claim_priority_order(self) -> None:
        low = self.queue.enqueue("ingest", {})
        high = self.queue.enqueue("ingest", {}, priority=5)
        claimed = self.queue.claim("w1")
        self.assertEqual(claimed["id"], high)
        self.assertNotEqual(low, high)

    def test_claim_empty(self) -> None:
        self.assertIsNone(self.queue.claim("w1"))

    def test_claim_sets_lease(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        claimed = self.queue.claim("w1")
        self.assertEqual(claimed["status"], "processing")
        self.assertEqual(claimed["leased_by"], "w1")
        self.assertGreater(claimed["lease_expires"], 0)

    def test_heartbeat_extends_lease(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        self.queue.claim("w1")
        self.clock["v"] = 30
        self.queue.heartbeat(tid)
        self.assertEqual(self.queue._tasks[tid]["lease_expires"], 90)

    def test_heartbeat_non_processing(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        with self.assertRaises(NotFoundError) as ctx:
            self.queue.heartbeat(tid)
        self.assertIn("is not processing", str(ctx.exception))

    def test_ack_completes(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        self.queue.claim("w1")
        self.queue.ack(tid)
        self.assertEqual(self.queue._tasks[tid]["status"], "completed")
        self.assertEqual(self.queue._tasks[tid]["leased_by"], "")

    def test_fail_retrying(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        self.queue.claim("w1")
        self.queue.fail(tid, "boom")
        task = self.queue._tasks[tid]
        self.assertEqual(task["status"], "retrying")
        self.assertEqual(task["retry"], 1)
        self.assertEqual(task["error"], "boom")

    def test_fail_dead_at_max_retry(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        self.queue.claim("w1")
        self.queue.fail(tid, "e1")
        self.queue.fail(tid, "e2")
        self.assertEqual(self.queue._tasks[tid]["status"], "dead")

    def test_reclaim_expired(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        self.queue.claim("w1")
        self.clock["v"] = 100
        self.assertEqual(self.queue.reclaim_expired(), [tid])
        self.assertEqual(self.queue._tasks[tid]["status"], "pending")

    def test_reclaim_keeps_fresh(self) -> None:
        tid = self.queue.enqueue("ingest", {})
        self.queue.claim("w1")
        self.assertEqual(self.queue.reclaim_expired(), [])

    def test_snapshot_ordered(self) -> None:
        self.queue.enqueue("a", {})
        self.queue.enqueue("b", {})
        snapshot = self.queue.snapshot()
        self.assertEqual([t["id"] for t in snapshot], ["task-1", "task-2"])


class TestRunIngest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MemoryStore()
        self.tenant = self.store.create_tenant("t1")
        self.kb = self.store.create_kb(self.tenant.id, "kb-1", "document")
        self.queue = TaskQueue()

    def test_happy_path(self) -> None:
        result = run_ingest(self.store, self.queue, self.tenant.id, self.kb.id, "y.md", "# 标题\n\n正文内容。")
        self.assertEqual(result["stages"], list(TaskStage))
        self.assertGreater(result["chunks"], 0)
        self.assertIn("knowledge_id", result)

    def test_two_ingests_create_distinct_knowledge(self) -> None:
        first = run_ingest(self.store, self.queue, self.tenant.id, self.kb.id, "a.md", "# 标题\n\n第一篇文档正文内容。")
        second = run_ingest(self.store, self.queue, self.tenant.id, self.kb.id, "b.md", "# 标题\n\n第二篇文档正文内容。")
        self.assertNotEqual(first["knowledge_id"], second["knowledge_id"])
        knowledges = self.store.list_knowledge(self.tenant.id, self.kb.id)
        self.assertEqual(len(knowledges), 2)
        second_chunks = [c for c in self.store.list_chunks(self.tenant.id, self.kb.id)
                         if c.knowledge_id == second["knowledge_id"]]
        self.assertTrue(second_chunks)
        self.assertTrue(all(c.knowledge_id == second["knowledge_id"] for c in second_chunks))

    def test_parse_failure(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            run_ingest(self.store, self.queue, self.tenant.id, self.kb.id, "x.pdf", "内容")
        self.assertIn("parse stage failed", str(ctx.exception))

    def test_empty_content_no_chunks(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            run_ingest(self.store, self.queue, self.tenant.id, self.kb.id, "x.md", "")
        self.assertIn("chunk stage produced no chunks", str(ctx.exception))


class TestAuditLogger(unittest.TestCase):
    def test_log_fields_and_isolation(self) -> None:
        logger = governance.AuditLogger()
        rec = logger.log("t1", "alice", "rbac.member_added", "kb-1", detail={"k": 1})
        self.assertEqual(rec.id, "audit-1")
        self.assertEqual(rec.actor, "alice")
        self.assertEqual(rec.action, "rbac.member_added")
        self.assertEqual(rec.result, "success")
        logger.log("t2", "bob", "view", "kb-9")
        self.assertEqual([r.tenant_id for r in logger.list("t1")], ["t1"])
        self.assertEqual(len(logger.list("t2")), 1)

    def test_custom_result(self) -> None:
        logger = governance.AuditLogger()
        rec = logger.log("t1", "u", "action", "r", result="denied")
        self.assertEqual(rec.result, "denied")


class TestTracer(unittest.TestCase):
    def test_root_child_tree(self) -> None:
        tracer = governance.Tracer()
        with tracer.start_span("root"):
            with tracer.start_span("child") as child:
                child.attrs["k"] = 1
        spans = tracer.export()
        self.assertEqual(spans[0]["parent_id"], None)
        self.assertEqual(spans[1]["parent_id"], 1)
        self.assertEqual(spans[0]["children"], [2])

    def test_error_status(self) -> None:
        tracer = governance.Tracer()
        try:
            with tracer.start_span("root"):
                raise RuntimeError("x")
        except RuntimeError:
            pass
        self.assertEqual(tracer.export()[0]["status"], "error")

    def test_export_fields(self) -> None:
        tracer = governance.Tracer()
        with tracer.start_span("s"):
            pass
        span = tracer.export()[0]
        for field in ("span_id", "parent_id", "name", "attrs", "children", "status"):
            self.assertIn(field, span)


class TestUsageMeter(unittest.TestCase):
    def test_tokens_and_calls_accumulate(self) -> None:
        meter = governance.UsageMeter()
        meter.record("t1", "m", "chat", 10)
        meter.record("t1", "m", "chat", 5)
        rows = meter.summary()
        self.assertEqual(rows[0]["tokens"], 15)
        self.assertEqual(rows[0]["calls"], 2)

    def test_summary_sorted_and_negative_clamped(self) -> None:
        meter = governance.UsageMeter()
        meter.record("t2", "m", "chat", -5)
        meter.record("t1", "m", "chat", 3)
        rows = meter.summary()
        self.assertEqual([r["tenant"] for r in rows], ["t1", "t2"])
        self.assertEqual(rows[1]["tokens"], 0)


class TestLangfuseExport(unittest.TestCase):
    def test_export_structure(self) -> None:
        tracer = governance.Tracer()
        with tracer.start_span("root"):
            with tracer.start_span("child"):
                pass
        traces = governance.langfuse_export(tracer)
        self.assertEqual(len(traces), 1)
        self.assertEqual(traces[0]["trace_id"], "trace-1")
        self.assertEqual(len(traces[0]["spans"]), 2)

    def test_empty_tracer(self) -> None:
        self.assertEqual(governance.langfuse_export(governance.Tracer()), [])


if __name__ == "__main__":
    unittest.main()
