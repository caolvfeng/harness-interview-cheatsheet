# -*- coding: utf-8 -*-
"""queue.py TaskQueue：认领顺序、心跳、完成 / 失败重试、取消、租约回收与批量驱动。"""
import unittest

from mini_ragflow.entities import TaskStatus
from mini_ragflow.errors import TaskStateError
from mini_ragflow.queue import TaskQueue
from mini_ragflow.repo import MemoryDB


def _setup(lease=30, max_retries=3):
    db = MemoryDB()
    t = db.create_tenant("t")
    kb = db.create_knowledgebase(t.id, "kb")
    doc = db.add_document(kb.id, t.id, "a.pdf", "内容")
    queue = TaskQueue(db, lease_seconds=lease, max_retries=max_retries)
    return db, doc, queue


class TestEnqueue(unittest.TestCase):
    def test_enqueue_defaults(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        self.assertEqual(task.doc_id, doc.id)
        self.assertEqual(task.from_page, 0)
        self.assertEqual(task.to_page, 100000000)
        self.assertEqual(task.priority, 0)
        self.assertEqual(task.task_type, "")
        self.assertEqual(task.status, TaskStatus.UNSTART.value)

    def test_enqueue_explicit(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id, from_page=1, to_page=10, priority=5, task_type="parse")
        self.assertEqual(task.from_page, 1)
        self.assertEqual(task.to_page, 10)
        self.assertEqual(task.priority, 5)
        self.assertEqual(task.task_type, "parse")


class TestClaim(unittest.TestCase):
    def test_claim_empty_returns_none(self):
        _, _, queue = _setup()
        self.assertIsNone(queue.claim("w1"))

    def test_claim_sets_running_state(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        claimed = queue.claim("w1", now=42)
        self.assertEqual(claimed.id, task.id)
        self.assertEqual(claimed.status, TaskStatus.RUNNING.value)
        self.assertEqual(claimed.begin_at, 42)
        self.assertEqual(claimed.progress, 0.0)
        self.assertEqual(claimed.progress_msg, "")

    def test_claim_priority_desc(self):
        db, doc, queue = _setup()
        low = queue.enqueue(doc.id, priority=0)
        high = queue.enqueue(doc.id, priority=5)
        first = queue.claim("w1")
        self.assertEqual(first.id, high.id)
        second = queue.claim("w2")
        self.assertEqual(second.id, low.id)

    def test_claim_same_priority_id_asc(self):
        db, doc, queue = _setup()
        t1 = queue.enqueue(doc.id)
        t2 = queue.enqueue(doc.id)
        first = queue.claim("w1")
        self.assertEqual(first.id, t1.id)
        second = queue.claim("w2")
        self.assertEqual(second.id, t2.id)


class TestHeartbeat(unittest.TestCase):
    def test_heartbeat_updates_begin_at(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.heartbeat(task.id, "w1", now=10)
        self.assertEqual(task.begin_at, 10)

    def test_heartbeat_not_running_raises(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        with self.assertRaises(TaskStateError) as ctx:
            queue.heartbeat(task.id, "w1", now=1)
        self.assertEqual(
            str(ctx.exception), f"task {task.id} is {task.status}, cannot heartbeat"
        )

    def test_heartbeat_other_worker_raises(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        with self.assertRaises(TaskStateError) as ctx:
            queue.heartbeat(task.id, "w2", now=1)
        self.assertIn("owned by another worker", str(ctx.exception))


class TestComplete(unittest.TestCase):
    def test_complete_done_state(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.complete(task.id, "w1", digest="abc", chunk_ids=["chunk-0001"])
        self.assertEqual(task.status, TaskStatus.DONE.value)
        self.assertEqual(task.progress, 1.0)
        self.assertEqual(task.digest, "abc")
        self.assertEqual(task.chunk_ids, ["chunk-0001"])

    def test_complete_not_running_raises(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        with self.assertRaises(TaskStateError) as ctx:
            queue.complete(task.id, "w1")
        self.assertEqual(
            str(ctx.exception), f"task {task.id} is {task.status}, cannot complete"
        )

    def test_complete_other_worker_raises(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        with self.assertRaises(TaskStateError) as ctx:
            queue.complete(task.id, "w2")
        self.assertIn("owned by another worker", str(ctx.exception))


class TestFailRetry(unittest.TestCase):
    def test_fail_below_max_back_to_unstart(self):
        db, doc, queue = _setup(max_retries=3)
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.fail(task.id, "w1", "解析超时", now=0)
        self.assertEqual(task.retry_count, 1)
        self.assertEqual(task.status, TaskStatus.UNSTART.value)
        self.assertIsNone(task.begin_at)
        self.assertEqual(task.progress_msg, "解析超时")

    def test_fail_at_max_retries_marked_fail(self):
        db, doc, queue = _setup(max_retries=3)
        task = queue.enqueue(doc.id)
        for _ in range(3):
            queue.claim("w1", now=0)
            queue.fail(task.id, "w1", "e", now=0)
        self.assertEqual(task.retry_count, 3)
        self.assertEqual(task.status, TaskStatus.FAIL.value)

    def test_fail_records_error_message(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.fail(task.id, "w1", "表格串行", now=0)
        self.assertEqual(task.progress_msg, "表格串行")

    def test_fail_not_running_raises(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        with self.assertRaises(TaskStateError) as ctx:
            queue.fail(task.id, "w1", "e")
        self.assertEqual(
            str(ctx.exception), f"task {task.id} is {task.status}, cannot fail"
        )


class TestCancel(unittest.TestCase):
    def test_cancel_unstart(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.cancel(task.id)
        self.assertEqual(task.status, TaskStatus.CANCEL.value)
        self.assertEqual(task.progress_msg, "cancelled")

    def test_cancel_running(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.cancel(task.id)
        self.assertEqual(task.status, TaskStatus.CANCEL.value)

    def test_cancel_done_raises(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.complete(task.id, "w1")
        with self.assertRaises(TaskStateError) as ctx:
            queue.cancel(task.id)
        self.assertEqual(
            str(ctx.exception), f"task {task.id} is {task.status}, cannot cancel"
        )


class TestReclaimExpired(unittest.TestCase):
    def test_reclaim_not_expired_at_boundary(self):
        db, doc, queue = _setup(lease=30)
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        expired = queue.reclaim_expired(now=30)
        self.assertEqual(expired, [])
        self.assertEqual(task.status, TaskStatus.RUNNING.value)

    def test_reclaim_expired_after_boundary(self):
        db, doc, queue = _setup(lease=30)
        task = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        expired = queue.reclaim_expired(now=31)
        self.assertEqual(expired, [task.id])
        self.assertEqual(task.status, TaskStatus.UNSTART.value)
        self.assertEqual(task.retry_count, 1)
        self.assertEqual(task.progress_msg, "lease expired")
        self.assertIsNone(task.begin_at)

    def test_reclaim_skips_non_running(self):
        db, doc, queue = _setup(lease=30)
        done = queue.enqueue(doc.id)
        queue.claim("w1", now=0)
        queue.complete(done.id, "w1")
        unstart = queue.enqueue(doc.id)
        expired = queue.reclaim_expired(now=100)
        self.assertEqual(expired, [])
        self.assertEqual(unstart.status, TaskStatus.UNSTART.value)


class TestRunPending(unittest.TestCase):
    def test_run_pending_normal(self):
        db, doc, queue = _setup()
        task = queue.enqueue(doc.id)
        digests = []

        def handler(t):
            digests.append(t.id)

        summaries = queue.run_pending(handler, worker_id="w1", now=0)
        self.assertEqual(len(summaries), 1)
        summary = summaries[0]
        self.assertEqual(
            set(summary.keys()), {"task_id", "status", "retry_count", "progress"}
        )
        self.assertEqual(summary["task_id"], task.id)
        self.assertEqual(summary["status"], TaskStatus.DONE.value)
        self.assertEqual(summary["retry_count"], 0)
        self.assertEqual(summary["progress"], 1.0)
        self.assertEqual(digests, [task.id])

    def test_run_pending_handler_exception(self):
        db, doc, queue = _setup(max_retries=3)
        task = queue.enqueue(doc.id)

        def handler(t):
            raise RuntimeError("boom")

        summaries = queue.run_pending(handler, worker_id="w1", now=0)
        # 失败回 UNSTART 后会被下一轮 claim 再次取出，直到重试次数耗尽置 FAIL
        self.assertEqual(len(summaries), 3)
        self.assertEqual(task.retry_count, 3)
        self.assertEqual(task.status, TaskStatus.FAIL.value)
        self.assertEqual(task.progress_msg, "boom")

    def test_run_pending_empty(self):
        _, _, queue = _setup()
        self.assertEqual(queue.run_pending(lambda t: None, worker_id="w1"), [])


if __name__ == "__main__":
    unittest.main()
