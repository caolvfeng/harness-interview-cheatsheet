# -*- coding: utf-8 -*-
"""第 22 章 异步与可观测 —— 任务队列重试/租约回收、Tracer span 树、token 用量计量、
Langfuse 风格导出。

真实锚点：
- 六个工作池硬隔离：``internal/types/task.go#L7-L26``；
- Langfuse/LiteFuse opt-in 上报：``internal/tracing/langfuse/config.go#L1-L12``；
- traceparent 注入队列载荷：``internal/tracing/langfuse/asynq.go#L18-L26``；
- 审计保留清理独立 Ticker：``internal/application/service/audit_log_retention.go#L12-L25``。
mini 模块：mini_weknora/{tasks,governance}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import AuditLogger, TaskQueue, Tracer, UsageMeter, langfuse_export


def main() -> None:
    print(S.section("22.1 队列重试与租约回收"))
    clock = {"now": 0}
    queue = TaskQueue(max_retry=3, lease_seconds=10, clock=lambda: clock["now"])
    t1 = queue.enqueue("ingest", {"name": "travel.md"})
    queue.claim("worker-1")
    clock["now"] = 11
    reclaimed = queue.reclaim_expired()
    snap = queue.snapshot()[0]
    print(S.kv("reclaimed", reclaimed))
    print(S.kv("task", {"status": snap["status"], "leased_by": snap["leased_by"], "retry": snap["retry"]}))

    print(S.section("22.2 失败重试计数（达到 max_retry 进入 dead）"))
    t2 = queue.enqueue("ingest", {"name": "procurement.md"})
    queue.fail(t2, "parse timeout")
    queue.fail(t2, "parse timeout")
    queue.fail(t2, "parse timeout")
    dead = next(t for t in queue.snapshot() if t["id"] == t2)
    print(S.kv("dead_task", {"status": dead["status"], "retry": dead["retry"], "error": dead["error"]}))

    print(S.section("22.3 Tracer span 树（父子嵌套）"))
    tracer = Tracer()
    with tracer.start_span("rag-turn", tenant="tenant-a"):
        with tracer.start_span("retrieve"):
            with tracer.start_span("rerank"):
                pass
    spans = tracer.export()
    print(S.kv("spans", spans))
    print(S.kv("span_count", len(spans)))

    print(S.section("22.4 用量计量（按租户/模型/类型累计 tokens 与调用次数）"))
    meter = UsageMeter()
    meter.record("tenant-a", "scripted-1", "chat", 120)
    meter.record("tenant-a", "scripted-1", "chat", 80)
    meter.record("tenant-b", "hash-1", "embedding", 64)
    summary = meter.summary()
    print(S.kv("summary", summary))
    print(S.kv("total_tokens", sum(r["tokens"] for r in summary)))

    print(S.section("22.5 审计留痕与 Langfuse 风格导出"))
    audit = AuditLogger()
    audit.log("tenant-a", "worker-1", "ingest.task_failed", t2, result="failure")
    print(S.kv("audit", [{"actor": r.actor, "action": r.action, "result": r.result}
                          for r in audit.list("tenant-a")]))
    traces = langfuse_export(tracer)
    print(S.kv("traces", traces))
    print(S.kv("note", "mini 队列/Trace/计量均为内存占位；真实侧对接 asynq 与 Langfuse，见 asynq.go#L18-L26"))


if __name__ == "__main__":
    main()
