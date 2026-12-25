"""demo_22 事件存储：RunEventStore、单调 seq、after_seq 重放与断档报错。

要点：
- RunManager 创建 run，runner 内按根/子代理 namespace 发射事件。
- 展示全部事件（seq/type/namespace）、after_seq 重放、store.types、count。
- 手动用 InMemoryRunEventStore 追加断档 seq，验证严格递增校验抛 ValueError。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import (
    InMemoryRunEventStore,
    RunEvent,
    RunManager,
)


def runner(ctx) -> str:
    ctx.emit("message.delta", {"chunk": "成本"})
    ctx.emit("subagent.started", {"agent": "sa-1"}, namespace="subagent:sa-1")
    ctx.emit("tool.started", {"tool": "web_search"})
    ctx.emit("subagent.finished", {"agent": "sa-1"}, namespace="subagent:sa-1")
    ctx.emit("message.delta", {"chunk": "结论"})
    return "done"


def main() -> None:
    stage("RunManager 执行带多 namespace 事件的 run")
    manager = RunManager()
    record = manager.run_sync("thread-22", "event store demo", runner)
    print(f"run status={record.status}")

    events = manager.events(record.run_id)
    events_trim = [
        {"seq": e.seq, "type": e.type, "namespace": e.namespace} for e in events
    ]
    replay_after_2 = [
        {"seq": e.seq, "type": e.type, "namespace": e.namespace}
        for e in manager.events(record.run_id, after_seq=2)
    ]
    types = manager.store.types(record.run_id)
    count = manager.store.count(record.run_id)

    stage("手动 store：seq 断档必须抛 ValueError")
    store = InMemoryRunEventStore()
    store.append(RunEvent(seq=1, run_id="run-gap", thread_id="t", type="a"))
    gap_error = None
    try:
        store.append(RunEvent(seq=3, run_id="run-gap", thread_id="t", type="b"))
    except ValueError as exc:
        gap_error = f"{type(exc).__name__}: {exc}"
    print(f"gap_error={gap_error}")

    finish(
        "demo_22_run_event_store",
        {
            "run_status": record.status,
            "events": events_trim,
            "replay_after_2": replay_after_2,
            "types": types,
            "count": count,
            "gap_error": gap_error,
        },
    )


if __name__ == "__main__":
    main()
