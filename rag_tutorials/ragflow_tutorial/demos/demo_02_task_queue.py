# -*- coding: utf-8 -*-
"""第 2 章 任务队列与状态机 —— enqueue / claim / heartbeat / complete / fail / cancel /
reclaim_expired / run_pending 的合法与非法转换；priority 大优先；重试到 max_retries 后 FAIL；
非法状态转换抛 TaskStateError（固定文案 ``task {id} is {status}, cannot {action}``）。

真实锚点：internal/ingestion（broker/租约/心跳/重试/过期回收）、internal/common/constants.go:38-44
（底层队列行级状态机）；commit 229eb4dc。本案例离线确定性运行：无随机、无时间。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import MemoryDB, TaskQueue, TaskStateError


def _new_db():
    db = MemoryDB()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "成本库")
    return db, kb


def _doc(db, kb, name):
    return db.add_document(kb.id, db.tenants[kb.tenant_id].id, name, "成本语料")


def _illegal(fn, *args):
    """捕获非法状态转换，返回异常类型与文案快照。"""
    try:
        fn(*args)
        return {"raised": False}
    except TaskStateError as exc:
        return {"raised": True, "error_type": "TaskStateError", "message": str(exc)}


def main() -> None:
    # 2.1 优先级调度：priority 大优先，同优先级按 id 升序
    db, kb = _new_db()
    d1, d2, d3 = (_doc(db, kb, f"doc-{i}") for i in (1, 2, 3))
    q = TaskQueue(db)
    q.enqueue(d1.id, priority=1, task_type="parse")
    q.enqueue(d2.id, priority=5, task_type="parse")
    q.enqueue(d3.id, priority=0, task_type="parse")
    order = [q.claim("w1").id for _ in range(3)]
    print(S.section("2.1 claim 调度顺序（priority 大优先，再按 id 升序）"))
    print(S.kv("claim_order", order))

    # 2.2 合法路径：claim → heartbeat → complete
    db, kb = _new_db()
    doc = _doc(db, kb, "doc-ok")
    q = TaskQueue(db, lease_seconds=30, max_retries=3)
    task = q.enqueue(doc.id, task_type="parse")
    claimed = q.claim("w1", now=0)
    q.heartbeat(task.id, "w1", now=10)
    q.complete(task.id, "w1", digest="digest-ok", chunk_ids=["chunk-0001"])
    after = db.get_task(task.id)
    print(S.section("2.2 合法闭环：claim → heartbeat → complete"))
    print(S.kv("task", {"id": after.id, "status": after.status, "progress": round(after.progress, 4),
                        "digest": after.digest, "chunk_ids": after.chunk_ids}))

    # 2.3 非法状态转换与越权 worker
    db, kb = _new_db()
    doc = _doc(db, kb, "doc-bad")
    q = TaskQueue(db)
    t = q.enqueue(doc.id)
    print(S.section("2.3 非法转换：未认领就 complete / fail / 越权 worker / 重复 complete"))
    print(S.kv("complete_without_claim", _illegal(q.complete, t.id, "w1")))
    print(S.kv("fail_without_claim", _illegal(q.fail, t.id, "w1", "boom")))
    q.claim("w1", now=0)
    print(S.kv("complete_by_other_worker", _illegal(q.complete, t.id, "w2")))
    q.complete(t.id, "w1")
    print(S.kv("double_complete", _illegal(q.complete, t.id, "w1")))

    # 2.4 失败重试：未到 max_retries 回 UNSTART，达到上限置 FAIL
    db, kb = _new_db()
    doc = _doc(db, kb, "doc-retry")
    q = TaskQueue(db, lease_seconds=30, max_retries=2)
    t = q.enqueue(doc.id)
    retry_rows = []
    for round_no in (1, 2):
        q.claim("w1", now=0)
        q.fail(t.id, "w1", f"boom-{round_no}", now=0)
        tk = db.get_task(t.id)
        retry_rows.append({"round": round_no, "retry_count": tk.retry_count, "status": tk.status,
                           "progress_msg": tk.progress_msg})
    print(S.section("2.4 失败重试到 max_retries=2 后 FAIL"))
    print(S.kv("retry_trace", retry_rows))

    # 2.5 租约过期回收：RUNNING 且超过 lease_seconds → UNSTART，retry_count +1
    db, kb = _new_db()
    doc = _doc(db, kb, "doc-lease")
    q = TaskQueue(db, lease_seconds=10, max_retries=3)
    t = q.enqueue(doc.id)
    q.claim("w1", now=0)
    expired = q.reclaim_expired(now=50)
    tk = db.get_task(t.id)
    print(S.section("2.5 reclaim_expired 租约过期回收"))
    print(S.kv("expired_ids", expired))
    print(S.kv("task", {"id": tk.id, "status": tk.status, "retry_count": tk.retry_count,
                        "progress_msg": tk.progress_msg}))

    # 2.6 取消：UNSTART 与 RUNNING 均可取消
    db, kb = _new_db()
    d1 = _doc(db, kb, "doc-c1")
    d2 = _doc(db, kb, "doc-c2")
    q = TaskQueue(db)
    t1 = q.enqueue(d1.id)
    t2 = q.enqueue(d2.id)
    q.cancel(t1.id)
    q.claim("w1", now=0)
    q.cancel(t2.id)
    print(S.section("2.6 cancel：UNSTART → CANCEL；RUNNING → CANCEL"))
    print(S.kv("cancelled", [{"id": db.get_task(x).id, "status": db.get_task(x).status,
                              "progress_msg": db.get_task(x).progress_msg} for x in (t1.id, t2.id)]))

    # 2.7 run_pending：成功 complete，异常 fail；返回每任务摘要
    db, kb = _new_db()
    d1 = _doc(db, kb, "doc-ok2")
    d2 = _doc(db, kb, "doc-err")
    q = TaskQueue(db, max_retries=1)
    q.enqueue(d1.id)
    q.enqueue(d2.id)

    def handler(task):
        doc_name = db.get_document(task.doc_id).name
        if "err" in doc_name:
            raise ValueError("boom")

    summaries = q.run_pending(handler, worker_id="w1", now=0, max_tasks=10)
    print(S.section("2.7 run_pending 批量驱动：成功完成 / 异常失败"))
    print(S.kv("summaries", summaries))


if __name__ == "__main__":
    main()
