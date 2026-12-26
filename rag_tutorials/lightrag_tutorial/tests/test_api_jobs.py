#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_api_jobs.py —— 覆盖 API 路由分发、JobQueue 状态机与 Workspace 隔离。

口径：
- ``list_routes`` 路由表；``handle_request`` 各路由 200/201 与 404 载荷；
  冲突 / 查询失败由调用方捕获（异常上抛，mini 不做错误映射）；
- ``JobQueue`` 入队 / 取出 / 完成 / 失败 / 取消 / 状态 / 列表 / 计数与非法转移；
- ``Workspace`` 引擎与队列隔离；``error_from_dict`` 还原。

全部离线，仅用 unittest 标准库。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

import _support as S  # noqa: E402
from mini_lightrag import (  # noqa: E402
    ConflictError,
    JobQueue,
    JobStatus,
    LightRAGError,
    QueryError,
    Workspace,
    error_from_dict,
    handle_request,
    list_routes,
)
from mini_lightrag.api import ROUTES  # noqa: E402


class TestRouteTable(unittest.TestCase):
    """路由表口径。"""

    def test_list_routes_six_entries(self) -> None:
        routes = list_routes()
        self.assertEqual(len(routes), 6)
        self.assertEqual(routes, list(ROUTES))

    def test_route_methods_and_paths(self) -> None:
        routes = list_routes()
        self.assertIn(("GET", "/health"), routes)
        self.assertIn(("POST", "/documents"), routes)
        self.assertIn(("DELETE", "/documents/:id"), routes)


class TestHandleRequest(unittest.TestCase):
    """纯函数请求分发。"""

    def setUp(self) -> None:
        self.engine, _ = S.build_engine()
        self.ws = Workspace("tutorial", engine=self.engine)

    def test_health(self) -> None:
        status, payload = handle_request("GET", "/health", workspace=self.ws)
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"status": "ok", "workspace": "tutorial"})

    def test_list_documents(self) -> None:
        status, payload = handle_request("GET", "/documents", workspace=self.ws)
        self.assertEqual(status, 200)
        self.assertEqual(payload["documents"]["processed"], 4)

    def test_query_endpoint(self) -> None:
        status, payload = handle_request("POST", "/query", {"query": "星舟物流"}, workspace=self.ws)
        self.assertEqual(status, 200)
        self.assertEqual(payload["mode"], "mix")
        self.assertFalse(payload["insufficient"])
        self.assertIn("sources", payload)

    def test_query_stream_endpoint(self) -> None:
        status, payload = handle_request("POST", "/query/stream", {"query": "冷链专线"}, workspace=self.ws)
        self.assertEqual(status, 200)
        self.assertFalse(payload["stream"])
        self.assertIsInstance(payload["chunks"], list)

    def test_delete_endpoint(self) -> None:
        status, payload = handle_request("DELETE", "/documents/doc-b", workspace=self.ws)
        self.assertEqual(status, 200)
        self.assertEqual(payload["deleted"]["deleted_chunks"], 1)

    def test_unknown_route_404(self) -> None:
        status, payload = handle_request("GET", "/nope", workspace=self.ws)
        self.assertEqual(status, 404)
        self.assertEqual(payload["code"], "not_found")
        self.assertEqual(payload["message"], "route not found: GET /nope")

    def test_post_insert_201(self) -> None:
        engine, _ = S.build_engine(insert=False)
        ws = Workspace("fresh", engine=engine)
        body = {
            "documents": [{"doc_id": "doc-a", "text": S.CORPUS[0]["text"]}],
        }
        status, payload = handle_request("POST", "/documents", body, workspace=ws)
        self.assertEqual(status, 201)
        self.assertEqual(payload["job"]["status"], "completed")
        self.assertEqual(payload["stats"]["documents"], 1)

    def test_duplicate_insert_raises_conflict(self) -> None:
        with self.assertRaises(ConflictError):
            handle_request("POST", "/documents", {"documents": [{"doc_id": "doc-a", "text": "重复"}]},
                           workspace=self.ws)

    def test_query_unknown_mode_raises(self) -> None:
        body = {"query": "问题", "param": {"mode": "bypass"}}
        with self.assertRaises(QueryError):
            handle_request("POST", "/query", body, workspace=self.ws)


class TestJobQueue(unittest.TestCase):
    """FIFO 作业队列状态机。"""

    def setUp(self) -> None:
        self.queue = JobQueue()
        self.j1 = self.queue.enqueue("doc-a", "insert")
        self.j2 = self.queue.enqueue("doc-b", "insert")

    def test_enqueue_ids_and_seq(self) -> None:
        self.assertEqual((self.j1.id, self.j2.id), ("job-1", "job-2"))
        self.assertEqual(self.j1.created_seq, 1)
        self.assertEqual(self.j1.status, JobStatus.PENDING)

    def test_next_takes_first_pending(self) -> None:
        job = self.queue.next()
        self.assertEqual(job.id, "job-1")
        self.assertEqual(job.status, JobStatus.PROCESSING)

    def test_next_second_after_first_processing(self) -> None:
        self.queue.next()
        second = self.queue.next()
        self.assertEqual(second.id, "job-2")

    def test_complete(self) -> None:
        self.queue.next()
        self.queue.complete("job-1")
        self.assertEqual(self.queue.status("job-1").status, JobStatus.COMPLETED)

    def test_fail_records_error(self) -> None:
        self.queue.fail("job-2", "坏 JSON")
        job = self.queue.status("job-2")
        self.assertEqual(job.status, JobStatus.FAILED)
        self.assertEqual(job.error, "坏 JSON")

    def test_cancel_pending(self) -> None:
        self.queue.cancel("job-1")
        self.assertEqual(self.queue.status("job-1").status, JobStatus.CANCELED)

    def test_cancel_completed_is_noop(self) -> None:
        self.queue.complete("job-1")
        self.queue.cancel("job-1")
        self.assertEqual(self.queue.status("job-1").status, JobStatus.COMPLETED)

    def test_list_all_ordered(self) -> None:
        jobs = self.queue.list()
        self.assertEqual([j["id"] for j in jobs], ["job-1", "job-2"])

    def test_list_filter_by_status(self) -> None:
        self.queue.complete("job-1")
        jobs = self.queue.list(JobStatus.COMPLETED)
        self.assertEqual([j["id"] for j in jobs], ["job-1"])

    def test_count(self) -> None:
        self.assertEqual(self.queue.count(), 2)

    def test_missing_job_raises(self) -> None:
        with self.assertRaises(Exception) as ctx:
            self.queue.status("job-99")
        self.assertEqual(str(ctx.exception), "job not found: job-99")

    def test_complete_missing_raises(self) -> None:
        with self.assertRaises(Exception):
            self.queue.complete("job-99")


class TestWorkspace(unittest.TestCase):
    """工作区隔离口径。"""

    def test_two_workspaces_isolated(self) -> None:
        ws1 = Workspace("one", engine=S.build_engine()[0])
        ws2 = Workspace("two")
        self.assertEqual(ws1.engine.astats()["documents"], 4)
        self.assertEqual(ws2.engine.astats()["documents"], 0)

    def test_workspace_stats(self) -> None:
        ws = Workspace("w", engine=S.build_engine()[0])
        stats = ws.stats()
        self.assertEqual(stats["workspace"], "w")
        self.assertEqual(stats["jobs"], 0)
        self.assertEqual(stats["engine"]["documents"], 4)

    def test_workspace_queue_independent(self) -> None:
        ws1 = Workspace("one")
        ws1.queue.enqueue("d1", "insert")
        ws2 = Workspace("two")
        self.assertEqual(ws2.queue.count(), 0)


class TestErrorRestore(unittest.TestCase):
    """错误响应体还原（API 回放）。"""

    def test_restore_by_class_name(self) -> None:
        payload = ConflictError("document already exists: doc-a").to_dict()
        payload["code"] = "ConflictError"  # 注册表按类名索引
        exc = error_from_dict(payload)
        self.assertIsInstance(exc, ConflictError)
        self.assertEqual(exc.message, "document already exists: doc-a")
        self.assertEqual(exc.status, 409)

    def test_restore_unknown_code_falls_back_root(self) -> None:
    # ``to_dict`` 输出的 code 是机器码（conflict），注册表按类名索引；
        # 直接回放机器码会回落基类，message 仍然保留。
        payload = ConflictError("x").to_dict()
        exc = error_from_dict(payload)
        self.assertIsInstance(exc, LightRAGError)
        self.assertEqual(exc.message, "x")

    def test_restore_details(self) -> None:
        exc = error_from_dict({"code": "ValidationError", "message": "m", "details": {"k": 1}})
        self.assertEqual(exc.details, {"k": 1})


if __name__ == "__main__":
    unittest.main(verbosity=2)
