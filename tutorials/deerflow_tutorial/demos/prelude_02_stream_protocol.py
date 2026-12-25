"""0.3 流式事件协议：RunManager 事件、SSE 帧、解析与断点续传。

runner 内通过 ctx.emit 下发 message.delta / tool.started / tool.finished；
run.finished 由 manager 在执行结束时自动补发。StreamBridge 把事件序列化成 SSE 帧，
支持 after_seq 与 Last-Event-ID 两种断点续传方式。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import RunManager, StreamBridge


def main() -> None:
    stage("RunManager.run_sync 执行带流式事件的 runner")
    manager = RunManager()

    def runner(ctx) -> str:
        ctx.emit("message.delta", {"text": "你好，"})
        ctx.emit("message.delta", {"text": "我是 echo 助手"})
        ctx.emit("tool.started", {"tool": "echo", "call_id": "call-1"})
        ctx.emit("tool.finished", {"tool": "echo", "call_id": "call-1", "ok": True})
        return "run 完成"

    record = manager.run_sync("t-stream", "演示流式协议", runner)
    event_types = manager.store.types(record.run_id)

    stage("StreamBridge 转 SSE 帧并解析")
    bridge = StreamBridge(manager)
    frames = bridge.stream(record.run_id)
    parsed = bridge.parse_frames("".join(frames))
    parsed_seqs = [frame["id"] for frame in parsed]

    stage("断点续传：after_seq=2 与 Last-Event-ID=2")
    resumed_after = bridge.stream(record.run_id, after_seq=2)
    resumed_last_id = bridge.stream(record.run_id, last_event_id="2")
    resumed_types = [
        frame["event"] for frame in bridge.parse_frames("".join(resumed_last_id))
    ]

    finish(
        "prelude_02_stream_protocol",
        {
            "run_id": record.run_id,
            "status": record.status,
            "event_types": event_types,
            "frame_count": len(frames),
            "parsed_seqs": parsed_seqs,
            "resumed_types": resumed_types,
            "resumed_frame_count": len(resumed_after),
        },
    )


if __name__ == "__main__":
    main()
