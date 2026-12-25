"""demo_23 流式桥接：StreamBridge 把事件转成 SSE 帧，支持断点续传、limit 与值快照保留。

要点：
- stream() 产出 SSE 帧，parse_frames() 解析回结构化字典。
- Last-Event-ID=3 续传、after_seq=2 + limit=2 裁剪。
- publish_values 4 次（max=3）只保留最后 3 个快照；子代理事件带独立 namespace。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import RunManager, StreamBridge


def runner(ctx) -> str:
    ctx.emit("message.delta", {"chunk": "调研"})
    ctx.emit("subagent.started", {"agent": "sa-1"}, namespace="subagent:sa-1")
    ctx.emit("tool.started", {"tool": "web_search"})
    ctx.emit("subagent.finished", {"agent": "sa-1"}, namespace="subagent:sa-1")
    ctx.emit("message.delta", {"chunk": "结论"})
    return "done"


def main() -> None:
    stage("RunManager 执行多事件 run，StreamBridge 转 SSE 帧")
    manager = RunManager()
    record = manager.run_sync("thread-23", "stream bridge", runner)
    bridge = StreamBridge(manager, max_values_snapshots=3)

    frames = bridge.stream(record.run_id)
    parsed = bridge.parse_frames("".join(frames))
    parsed_trim = [
        {"id": f["id"], "event": f["event"], "namespace": f["data"].get("namespace")}
        for f in parsed
    ]

    stage("断点续传：Last-Event-ID=3；after_seq=2 + limit=2")
    resumed = bridge.parse_frames("".join(bridge.stream(record.run_id, last_event_id="3")))
    resumed_seqs = [f["id"] for f in resumed]
    limited = bridge.stream(record.run_id, after_seq=2, limit=2)
    limited_count = len(limited)
    print(f"resumed_seqs={resumed_seqs} limited_count={limited_count}")

    stage("publish_values 4 次，max=3 只保留最后 3 个快照")
    namespaces = ["root", "subagent:sa-1", "root", "subagent:sa-1"]
    for idx, ns in enumerate(namespaces):
        bridge.publish_values(record.run_id, {"step": idx, "stage": f"turn-{idx}"}, namespace=ns)
    snapshots = bridge.values_snapshots(record.run_id)
    values_count = len(snapshots)
    values_namespaces = [s["namespace"] for s in snapshots]
    print(f"values_count={values_count} values_namespaces={values_namespaces}")

    finish(
        "demo_23_stream_bridge",
        {
            "run_status": record.status,
            "parsed": parsed_trim,
            "resumed_seqs": resumed_seqs,
            "limited_count": limited_count,
            "values_count": values_count,
            "values_namespaces": values_namespaces,
            "first_frame": frames[0],
        },
    )


if __name__ == "__main__":
    main()
