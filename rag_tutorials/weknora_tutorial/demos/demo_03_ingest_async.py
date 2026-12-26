# -*- coding: utf-8 -*-
"""第 3 章 上传与异步链路 —— 演示任务队列的入队/领取/心跳/确认/失败重试/死信/租约回收，
并跑通五阶段摄取管线 parse → chunk → embed → index → publish，打印各阶段产物。

真实锚点：
- 上传入口先校验 KB 权限再限体积：``internal/handler/knowledge.go#L358-L378``；
- 六个工作池：``internal/types/task.go#L6-L29``；
- 队列常量 11 个：``internal/types/task.go#L31-L53``；
- worker 重试计数与幂等：``internal/application/service/knowledge_process.go#L1562-L1585``；
- 处理阶段 DAG：``internal/types/knowledge_span.go#L43-L76``。
mini 模块：mini_weknora/{tasks,chunker,docreader,embedding,index}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import STAGES, TaskQueue, run_ingest


def main() -> None:
    fx = S.make_store()
    kb = S.make_kb(fx.store, fx.tenant_a.id, "摄取知识库", creator_id=fx.contributor.id)

    print(S.section("3.1 五阶段管线（STAGES 顺序）"))
    print(S.kv("stages", list(STAGES)))

    # 直接跑一次五阶段摄取，展示各阶段产物计数
    index = S.make_index()
    embedder = S.make_embedder()
    ingest = run_ingest(
        fx.store, TaskQueue(), fx.tenant_a.id, kb.id,
        "差旅费报销制度.md", S.policy_text("travel_expense"),
        index=index, embedder=embedder,
    )
    print(S.kv("ingest", {"knowledge_id": ingest["knowledge_id"], "chunks": ingest["chunks"],
                          "tables": ingest["tables"], "images": ingest["images"],
                          "ocr_events": ingest["ocr_events"]}))

    # 第二次摄取：每次新建独立 Knowledge，不复用上一篇 knowledge_id（内核已修复）
    ingest2 = run_ingest(
        fx.store, TaskQueue(), fx.tenant_a.id, kb.id,
        "采购管理办法.md", S.policy_text("procurement"),
        index=index, embedder=embedder,
    )
    print(S.kv("ingest_second", {"knowledge_id": ingest2["knowledge_id"],
                                 "chunks": ingest2["chunks"]}))
    print(S.kv("independent_knowledge", ingest["knowledge_id"] != ingest2["knowledge_id"]))
    print(S.kv("index_stats", index.stats()))

    print(S.section("3.2 任务队列：入队 → 领取 → 心跳 → 确认"))
    queue = TaskQueue(workers=4, max_retry=3, lease_seconds=60)
    task_id = queue.enqueue("ingest", {"kb_id": kb.id, "name": "采购管理办法.md"}, priority=0)
    claimed = queue.claim("worker-1")
    queue.heartbeat(task_id)
    queue.ack(task_id)
    print(S.kv("task", {"id": task_id, "type": claimed["type"], "status": queue.snapshot()[0]["status"],
                        "leased_by": claimed["leased_by"]}))

    print(S.section("3.3 失败重试：retrying → dead（max_retry=3）"))
    q2 = TaskQueue(max_retry=3)
    t2 = q2.enqueue("ingest", {"name": "info_security.md"})
    q2.claim("worker-2")
    q2.fail(t2, "parse stage failed: unsupported file")
    snap1 = q2.snapshot()[0]
    q2.fail(t2, "chunk stage empty")
    snap2 = q2.snapshot()[0]
    q2.fail(t2, "embed stage failed")
    snap3 = q2.snapshot()[0]
    print(S.kv("after_fail_1", {"retry": snap1["retry"], "status": snap1["status"], "error": snap1["error"]}))
    print(S.kv("after_fail_2", {"retry": snap2["retry"], "status": snap2["status"]}))
    print(S.kv("after_fail_3", {"retry": snap3["retry"], "status": snap3["status"]}))

    print(S.section("3.4 租约回收：心跳过期后回到 pending"))
    clock = {"now": 0}
    q3 = TaskQueue(lease_seconds=10, clock=lambda: clock["now"])
    t3 = q3.enqueue("ingest", {"name": "supplier.md"})
    q3.claim("worker-3")
    clock["now"] = 11  # 超过租约
    reclaimed = q3.reclaim_expired()
    snap = q3.snapshot()[0]
    print(S.kv("reclaimed", reclaimed))
    print(S.kv("task_status", {"status": snap["status"], "leased_by": snap["leased_by"]}))


if __name__ == "__main__":
    main()
