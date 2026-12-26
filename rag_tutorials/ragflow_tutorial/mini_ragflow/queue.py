# -*- coding: utf-8 -*-
"""mini_ragflow.queue —— 任务队列与状态机。

真实侧摄取队列在 `internal/ingestion`（broker/租约/心跳/重试/过期回收），行级状态机见
`internal/common/constants.go:38-44`（CREATED/SCHEDULED/RUNNING/…）；mini 复刻
「认领—心跳—完成/失败—租约过期回收—失败重试」闭环，状态值沿用文档状态 0–4。
"""
from typing import Any, Callable, Optional

from .entities import TaskStatus
from .errors import TaskStateError


class TaskQueue:
    """基于 ``MemoryDB`` 的内存任务队列。

    Args:
        db: 仓储实例。
        lease_seconds: 租约时长（秒）；超过该时长未心跳的 RUNNING 任务被回收。
        max_retries: 失败重试次数上限，超过后置 FAIL。
    """

    def __init__(self, db: Any, lease_seconds: int = 30, max_retries: int = 3) -> None:
        self.db = db
        self.lease_seconds = lease_seconds
        self.max_retries = max_retries
        self._owners: dict[str, str] = {}

    # ── 内部工具 ──────────────────────────────────────────────────────

    def _check(self, task: Any, expected: tuple[str, ...], action: str) -> None:
        if task.status not in expected:
            raise TaskStateError(f"task {task.id} is {task.status}, cannot {action}")

    def _check_owner(self, task: Any, worker_id: str, action: str) -> None:
        if self._owners.get(task.id) != worker_id:
            raise TaskStateError(f"task {task.id} is owned by another worker, cannot {action}")

    # ── 入队 / 认领 ───────────────────────────────────────────────────

    def enqueue(
        self,
        doc_id: str,
        from_page: int = 0,
        to_page: int = 100000000,
        priority: int = 0,
        task_type: str = "",
    ) -> Any:
        task = self.db.create_task(doc_id, from_page=from_page, to_page=to_page, task_type=task_type)
        task.priority = priority
        return task

    def claim(self, worker_id: str, now: int = 0) -> Optional[Any]:
        candidates = [
            t for t in self.db.tasks.values() if t.status == TaskStatus.UNSTART.value
        ]
        candidates.sort(key=lambda t: (-t.priority, t.id))
        if not candidates:
            return None
        task = candidates[0]
        self._check(task, (TaskStatus.UNSTART.value,), "claim")
        task.status = TaskStatus.RUNNING.value
        task.begin_at = now
        task.progress = 0.0
        task.progress_msg = ""
        self._owners[task.id] = worker_id
        return task

    def heartbeat(self, task_id: str, worker_id: str, now: int) -> None:
        task = self.db.get_task(task_id)
        self._check(task, (TaskStatus.RUNNING.value,), "heartbeat")
        self._check_owner(task, worker_id, "heartbeat")
        task.begin_at = now

    # ── 终态转换 ──────────────────────────────────────────────────────

    def complete(
        self,
        task_id: str,
        worker_id: str,
        digest: str = "",
        chunk_ids: Optional[list[str]] = None,
    ) -> None:
        task = self.db.get_task(task_id)
        self._check(task, (TaskStatus.RUNNING.value,), "complete")
        self._check_owner(task, worker_id, "complete")
        task.status = TaskStatus.DONE.value
        task.progress = 1.0
        task.digest = digest
        task.chunk_ids = list(chunk_ids or [])
        self._owners.pop(task_id, None)

    def fail(self, task_id: str, worker_id: str, error: str, now: int = 0) -> None:
        task = self.db.get_task(task_id)
        self._check(task, (TaskStatus.RUNNING.value,), "fail")
        self._check_owner(task, worker_id, "fail")
        task.retry_count += 1
        task.progress_msg = error
        if task.retry_count < self.max_retries:
            task.status = TaskStatus.UNSTART.value
            task.begin_at = None
            self._owners.pop(task_id, None)
        else:
            task.status = TaskStatus.FAIL.value
            self._owners.pop(task_id, None)

    def cancel(self, task_id: str) -> None:
        task = self.db.get_task(task_id)
        self._check(task, (TaskStatus.UNSTART.value, TaskStatus.RUNNING.value), "cancel")
        task.status = TaskStatus.CANCEL.value
        task.progress_msg = "cancelled"
        self._owners.pop(task_id, None)

    def reclaim_expired(self, now: int) -> list[str]:
        expired: list[str] = []
        for task in self.db.tasks.values():
            if task.status != TaskStatus.RUNNING.value:
                continue
            begin_at = task.begin_at if task.begin_at is not None else 0
            if now - begin_at > self.lease_seconds:
                task.status = TaskStatus.UNSTART.value
                task.retry_count += 1
                task.progress_msg = "lease expired"
                task.begin_at = None
                expired.append(task.id)
                self._owners.pop(task.id, None)
        return sorted(expired)

    # ── 批量驱动 ────────────────────────────────────────────────────

    def run_pending(
        self,
        handler: Callable[[Any], Any],
        worker_id: str = "w1",
        now: int = 0,
        max_tasks: int = 100,
    ) -> list[dict[str, Any]]:
        summaries: list[dict[str, Any]] = []
        for _ in range(max_tasks):
            task = self.claim(worker_id, now=now)
            if task is None:
                break
            try:
                handler(task)
                self.complete(task.id, worker_id)
            except Exception as exc:  # noqa: BLE001 - 队列兜底捕获所有执行异常
                self.fail(task.id, worker_id, str(exc), now=now)
            summaries.append(
                {
                    "task_id": task.id,
                    "status": task.status,
                    "retry_count": task.retry_count,
                    "progress": task.progress,
                }
            )
        return summaries
