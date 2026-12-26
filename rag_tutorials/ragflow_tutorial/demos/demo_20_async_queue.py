# -*- coding: utf-8 -*-
"""第 20 章 异步与队列：演示 TaskQueue 的租约过期回收（lease_seconds 过期后
reclaim_expired 重投）、两个 worker 按 priority→id 顺序认领交替，以及 run_pending
在 handler 抛异常时 fail 并重试直到 FAIL；返回每任务摘要 dict。所有时间均传整数常量 now。

真实锚点：internal/ingestion/ingestor（commit 229eb4dc，摄取 broker / 租约 / 心跳 /
重试 / 回收）；底层行级状态机字符串见 internal/common/constants.go:38-44
（CREATED/SCHEDULED/RUNNING/COMPLETED/FAILED/STOPPED）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import MemoryDB, TaskQueue, TaskStatus


def _new_db_with_doc(content: str = "线束选型语料。"):
    db = MemoryDB()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "成本库")
    doc = db.add_document(kb.id, tenant.id, "doc-1", content)
    return db, doc


def main() -> None:
    print(S.section("租约过期：claim 后超过 lease_seconds，reclaim_expired 回收重投"))
    db1, doc1 = _new_db_with_doc()
    q1 = TaskQueue(db1, lease_seconds=30, max_retries=3)
    t1 = q1.enqueue(doc1.id)
    claimed = q1.claim("w1", now=0)
    expired = q1.reclaim_expired(now=60)
    t1_back = db1.get_task(t1.id)
    print(S.kv("expired_tasks", expired))
    print(S.kv("reclaimed_status", t1_back.status))
    print(S.kv("reclaimed_retry_count", t1_back.retry_count))
    print(S.kv("reclaimed_progress_msg", t1_back.progress_msg))
    retaken = q1.claim("w2", now=60)
    print(S.kv("retaken_by", {"worker": "w2", "task_id": retaken.id, "status": retaken.status}))

    print(S.section("双 worker 认领：priority 大优先，同级按 id 升序"))
    db2, doc2 = _new_db_with_doc()
    q2 = TaskQueue(db2, lease_seconds=30, max_retries=3)
    q2.enqueue(doc2.id, priority=10)
    q2.enqueue(doc2.id, priority=10)
    q2.enqueue(doc2.id, priority=0)
    q2.enqueue(doc2.id, priority=0)
    ownership = []
    for worker in ("w1", "w2", "w1", "w2"):
        task = q2.claim(worker, now=0)
        ownership.append({"worker": worker, "task_id": task.id, "priority": task.priority})
    print(S.kv("claim_sequence", ownership))

    print(S.section("handler 异常：fail → 重试直到 FAIL"))
    db3, doc3 = _new_db_with_doc()
    q3 = TaskQueue(db3, lease_seconds=30, max_retries=3)
    q3.enqueue(doc3.id)

    def always_fail(task):
        raise RuntimeError("解析失败：表格为空")

    summaries = q3.run_pending(always_fail, worker_id="w1", now=0, max_tasks=10)
    print(S.kv("summaries", summaries))
    final = db3.get_task(summaries[-1]["task_id"])
    print(S.kv("final_status", final.status))
    print(S.kv("final_retry_count", final.retry_count))
    print(S.kv("final_progress_msg", final.progress_msg))
    print(S.kv("status_values", {s.name: s.value for s in TaskStatus}))


if __name__ == "__main__":
    main()
