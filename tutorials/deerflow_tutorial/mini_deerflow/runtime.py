"""运行生命周期、事件存储与 SSE 桥接。

真实 DeerFlow 的 runtime/ 包含 runs/manager.py、runs/worker.py、events/store/*、stream_bridge/*、journal.py。
离线版保留三条契约：
1) 每个 run 的状态机（queued/running/completed/failed/cancelled/interrupted）
2) 每个事件有单调 seq，可按 after_seq / Last-Event-ID 重放
3) SSE 帧带 id/event/data，子代理事件带 namespace，不伪装成根事件
"""
from __future__ import annotations

import copy
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator


class RunStatus:
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"
    TERMINAL = {COMPLETED, FAILED, CANCELLED, INTERRUPTED}


@dataclass
class RunEvent:
    seq: int
    run_id: str
    thread_id: str
    type: str
    data: dict[str, Any] = field(default_factory=dict)
    namespace: str = "root"

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "run_id": self.run_id,
            "thread_id": self.thread_id,
            "type": self.type,
            "namespace": self.namespace,
            "data": copy.deepcopy(self.data),
        }


@dataclass
class RunRecord:
    run_id: str
    thread_id: str
    status: str
    input: str
    config: dict[str, Any] = field(default_factory=dict)
    output: str = ""
    error: dict[str, Any] | None = None
    created_seq: int = 0
    finished_seq: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "thread_id": self.thread_id,
            "status": self.status,
            "input": self.input,
            "config": copy.deepcopy(self.config),
            "output": self.output,
            "error": copy.deepcopy(self.error),
            "created_seq": self.created_seq,
            "finished_seq": self.finished_seq,
            "metadata": copy.deepcopy(self.metadata),
        }


class RunEventStore(ABC):
    @abstractmethod
    def append(self, event: RunEvent) -> RunEvent:
        raise NotImplementedError

    @abstractmethod
    def list(self, run_id: str, *, after_seq: int = 0) -> list[RunEvent]:
        raise NotImplementedError

    def count(self, run_id: str) -> int:
        return len(self.list(run_id))


class InMemoryRunEventStore(RunEventStore):
    """线程安全不在本层保证（同步演示）；关键是每个 run 内 seq 严格递增。"""

    def __init__(self) -> None:
        self.events: dict[str, list[RunEvent]] = {}
        self.last_seq: dict[str, int] = {}

    def append(self, event: RunEvent) -> RunEvent:
        current = self.last_seq.get(event.run_id, 0) + 1
        if event.seq != current:
            raise ValueError(f"事件 seq 必须连续：期望 {current}，得到 {event.seq}")
        self.last_seq[event.run_id] = current
        self.events.setdefault(event.run_id, []).append(event)
        return event

    def list(self, run_id: str, *, after_seq: int = 0) -> list[RunEvent]:
        return [e for e in self.events.get(run_id, []) if e.seq > after_seq]

    def types(self, run_id: str) -> list[str]:
        return [e.type for e in self.events.get(run_id, [])]


@dataclass
class RunContext:
    run_id: str
    thread_id: str
    manager: "RunManager"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def cancelled(self) -> bool:
        return self.manager.is_cancelled(self.run_id)

    def emit(self, event_type: str, data: dict[str, Any] | None = None, *, namespace: str = "root") -> RunEvent:
        return self.manager.emit(self.run_id, event_type, data or {}, namespace=namespace)


RunnerFn = Callable[[RunContext], "str | tuple[str, str] | dict[str, Any]"]


class RunManager:
    def __init__(self, store: RunEventStore | None = None) -> None:
        self.store = store or InMemoryRunEventStore()
        self.runs: dict[str, RunRecord] = {}
        self.thread_runs: dict[str, list[str]] = {}
        self._seq = 0
        self.cancel_flags: set[str] = set()

    def create_run(
        self,
        thread_id: str,
        input_text: str,
        *,
        config: dict[str, Any] | None = None,
        run_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> RunRecord:
        self._seq += 1
        run_id = run_id or f"run-{self._seq:04d}"
        record = RunRecord(
            run_id=run_id,
            thread_id=thread_id,
            status=RunStatus.QUEUED,
            input=input_text,
            config=dict(config or {}),
            metadata=dict(metadata or {}),
        )
        self.runs[run_id] = record
        self.thread_runs.setdefault(thread_id, []).append(run_id)
        record.created_seq = self.store.last_seq.get(run_id, 0) + 1
        self.emit(run_id, "run.created", {"input": input_text, "status": RunStatus.QUEUED})
        return record

    def emit(self, run_id: str, event_type: str, data: dict[str, Any] | None = None, *, namespace: str = "root") -> RunEvent:
        run = self.runs[run_id]
        seq = self.store.last_seq.get(run_id, 0) + 1
        event = RunEvent(
            seq=seq,
            run_id=run_id,
            thread_id=run.thread_id,
            type=event_type,
            data=dict(data or {}),
            namespace=namespace,
        )
        return self.store.append(event)

    def is_cancelled(self, run_id: str) -> bool:
        return run_id in self.cancel_flags

    def cancel(self, run_id: str) -> bool:
        run = self.runs.get(run_id)
        if run is None or run.status in RunStatus.TERMINAL:
            return False
        self.cancel_flags.add(run_id)
        run.status = RunStatus.CANCELLED
        run.finished_seq = self.store.last_seq.get(run_id, 0) + 1
        self.emit(run_id, "run.cancelled", {"reason": "cancelled_by_caller"})
        return True

    def execute(self, run_id: str, runner: RunnerFn) -> RunRecord:
        run = self.runs[run_id]
        if run.status == RunStatus.CANCELLED:
            return run
        run.status = RunStatus.RUNNING
        self.emit(run_id, "run.started", {"status": RunStatus.RUNNING})
        ctx = RunContext(run_id=run_id, thread_id=run.thread_id, manager=self)
        try:
            output = runner(ctx)
            if ctx.cancelled:
                run.status = RunStatus.CANCELLED
                if not run.error:
                    run.error = {"code": "cancelled", "message": "run cancelled"}
            elif isinstance(output, dict):
                status = output.get("status", RunStatus.COMPLETED)
                run.status = status
                run.output = str(output.get("output", ""))
                if "error" in output and output["error"] is not None:
                    run.error = dict(output["error"])
                if "checkpoint_id" in output:
                    run.metadata["checkpoint_id"] = output["checkpoint_id"]
            elif isinstance(output, tuple) and len(output) == 2:
                run.status, run.output = output[0], str(output[1])
            else:
                run.status = RunStatus.COMPLETED
                run.output = str(output or "")
        except Exception as exc:
            run.status = RunStatus.FAILED
            run.error = {"code": "runner_error", "message": f"{type(exc).__name__}: {exc}"}
        run.finished_seq = self.store.last_seq.get(run_id, 0) + 1
        if run.status == RunStatus.INTERRUPTED:
            self.emit(run_id, "run.interrupted", {"reason": run.metadata.get("interrupt_reason", "interrupt")})
        elif run.status == RunStatus.CANCELLED:
            if not any(e.type == "run.cancelled" for e in self.store.list(run_id)):
                self.emit(run_id, "run.cancelled", {"reason": "cancelled_during_execution"})
        elif run.status == RunStatus.FAILED:
            self.emit(run_id, "run.failed", run.error or {"code": "unknown"})
        else:
            self.emit(run_id, "run.finished", {"output": run.output[:200]})
        return run

    def run_sync(
        self,
        thread_id: str,
        input_text: str,
        runner: RunnerFn,
        *,
        config: dict[str, Any] | None = None,
    ) -> RunRecord:
        record = self.create_run(thread_id, input_text, config=config)
        return self.execute(record.run_id, runner)

    def get_run(self, run_id: str) -> RunRecord | None:
        return self.runs.get(run_id)

    def list_runs(self, thread_id: str) -> list[RunRecord]:
        return [self.runs[r] for r in self.thread_runs.get(thread_id, [])]

    def events(self, run_id: str, *, after_seq: int = 0) -> list[RunEvent]:
        return self.store.list(run_id, after_seq=after_seq)


class StreamBridge:
    """把 RunEventStore 中的事件转换为 SSE 帧；支持 Last-Event-ID 断点续传。"""

    def __init__(self, manager: RunManager, *, max_values_snapshots: int = 3) -> None:
        self.manager = manager
        self.max_values_snapshots = max_values_snapshots
        self._values: dict[str, list[dict[str, Any]]] = {}

    def publish_values(self, run_id: str, values: dict[str, Any], *, namespace: str = "root") -> None:
        buckets = self._values.setdefault(run_id, [])
        buckets.append({"namespace": namespace, "values": copy.deepcopy(values)})
        if len(buckets) > self.max_values_snapshots:
            del buckets[: len(buckets) - self.max_values_snapshots]

    def values_snapshots(self, run_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._values.get(run_id, []))

    @staticmethod
    def frame(event: RunEvent) -> str:
        payload = {
            "seq": event.seq,
            "run_id": event.run_id,
            "thread_id": event.thread_id,
            "namespace": event.namespace,
            "type": event.type,
            "data": event.data,
        }
        data = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return f"id: {event.seq}\nevent: {event.type}\ndata: {data}\n\n"

    @staticmethod
    def parse_last_event_id(header_value: str | None) -> int:
        if not header_value:
            return 0
        try:
            return max(0, int(header_value.strip()))
        except ValueError:
            return 0

    def stream(
        self,
        run_id: str,
        *,
        after_seq: int = 0,
        last_event_id: str | None = None,
        limit: int | None = None,
    ) -> list[str]:
        cursor = max(after_seq, self.parse_last_event_id(last_event_id))
        events = self.manager.events(run_id, after_seq=cursor)
        if limit is not None:
            events = events[:limit]
        return [self.frame(e) for e in events]

    def stream_text(self, run_id: str, *, after_seq: int = 0, last_event_id: str | None = None) -> str:
        return "".join(self.stream(run_id, after_seq=after_seq, last_event_id=last_event_id))

    def parse_frames(self, text: str) -> list[dict[str, Any]]:
        frames: list[dict[str, Any]] = []
        for block in text.split("\n\n"):
            if not block.strip():
                continue
            parsed: dict[str, Any] = {}
            data_lines: list[str] = []
            for line in block.splitlines():
                if line.startswith("id: "):
                    parsed["id"] = int(line[4:])
                elif line.startswith("event: "):
                    parsed["event"] = line[7:]
                elif line.startswith("data: "):
                    data_lines.append(line[6:])
            if data_lines:
                parsed["data"] = json.loads("\n".join(data_lines))
            frames.append(parsed)
        return frames