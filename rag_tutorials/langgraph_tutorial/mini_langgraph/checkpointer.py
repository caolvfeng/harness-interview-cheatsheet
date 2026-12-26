# -*- coding: utf-8 -*-
"""mini_langgraph.checkpointer —— 复刻 langgraph.checkpoint.memory.InMemorySaver（按 thread 落盘）。

真实侧 ``InMemorySaver``（checkpoint/memory/__init__.py）实现 BaseCheckpointSaver：
- ``put(config, checkpoint, metadata, new_versions)`` 存一个检查点；
- ``put_writes(config, writes, task_id)`` 存该检查点下某任务的写入（用于崩溃恢复）；
- ``get_tuple(config)`` 取 ``("configurable"]["thread_id"]`` 对应线程的最新（或指定 checkpoint_id 的）检查点；
- ``list(config)`` 按时间倒序产出历史；另有 SQLite/Postgres 版本。

mini 的 checkpoint 字典字段：``v``、``id``、``ts``、``channel_values``、``channel_versions``、
``pending_tasks``（mini 扩展字段：记录中断/待执行任务，真实侧存在待写入表与任务路径里）。
"""
from __future__ import annotations

import copy
import datetime as _dt
import itertools
from dataclasses import dataclass, field
from typing import Any, Iterator, Sequence


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


@dataclass
class CheckpointTuple:
    """真实侧 CheckpointTuple(config, checkpoint, metadata, parent_config, pending_writes)。"""

    config: dict
    checkpoint: dict
    metadata: dict = field(default_factory=dict)
    parent_config: dict | None = None
    pending_writes: list = field(default_factory=list)


def _thread_key(config: dict) -> tuple[str, str]:
    conf = (config or {}).get("configurable", {})
    tid = conf.get("thread_id")
    if tid is None:
        raise ValueError(
            "Checkpointer requires a 'thread_id' in config['configurable'], e.g. "
            "{'configurable': {'thread_id': 't1'}}."
        )
    return str(tid), str(conf.get("checkpoint_ns", ""))


class InMemorySaver:
    def __init__(self, *, serde: Any = None, factory: Any = None):
        self.serde = serde
        self.factory = factory
        self.storage: dict[tuple[str, str], dict[str, dict]] = {}
        self.writes: dict[tuple, tuple[str, Any]] = {}
        self._seq = itertools.count(1)

    # -- 写 ------------------------------------------------------------------
    def put(self, config: dict, checkpoint: dict, metadata: dict, new_versions: dict) -> dict:
        tid, ns = _thread_key(config)
        n = next(self._seq)
        cp = copy.deepcopy(checkpoint)
        cp["id"] = f"ckpt-{n:04d}"
        cp["ts"] = _now_iso()
        cp["channel_versions"] = dict(new_versions)
        bucket = self.storage.setdefault((tid, ns), {})
        parent_id = config.get("configurable", {}).get("checkpoint_id")
        bucket[cp["id"]] = {
            "checkpoint": cp,
            "metadata": copy.deepcopy(metadata or {}),
            "parent": parent_id,
            "seq": n,
        }
        return {"configurable": {"thread_id": tid, "checkpoint_ns": ns, "checkpoint_id": cp["id"]}}

    def put_writes(self, config: dict, writes: Sequence[tuple[str, Any]], task_id: str, task_path: str = "") -> None:
        conf = (config or {}).get("configurable", {})
        tid = str(conf.get("thread_id"))
        ns = str(conf.get("checkpoint_ns", ""))
        cid = conf.get("checkpoint_id")
        for i, (channel, value) in enumerate(writes):
            self.writes[(tid, ns, cid, task_id, i)] = (channel, copy.deepcopy(value))

    # -- 读 ------------------------------------------------------------------
    def get_tuple(self, config: dict) -> CheckpointTuple | None:
        tid, ns = _thread_key(config)
        bucket = self.storage.get((tid, ns))
        if not bucket:
            return None
        cid = (config.get("configurable") or {}).get("checkpoint_id")
        if cid is not None:
            rec = bucket.get(cid)
            if rec is None:
                return None
        else:
            cid = max(bucket, key=lambda k: bucket[k]["seq"])
            rec = bucket[cid]
        parent = rec["parent"]
        parent_config = (
            {"configurable": {"thread_id": tid, "checkpoint_ns": ns, "checkpoint_id": parent}}
            if parent else None
        )
        writes = [
            list(w) for key, w in self.writes.items()
            if key[0] == tid and key[1] == ns and key[2] == cid
        ]
        return CheckpointTuple(
            config={"configurable": {"thread_id": tid, "checkpoint_ns": ns, "checkpoint_id": cid}},
            checkpoint=copy.deepcopy(rec["checkpoint"]),
            metadata=copy.deepcopy(rec["metadata"]),
            parent_config=parent_config,
            pending_writes=writes,
        )

    def list(
        self,
        config: dict | None,
        *,
        filter: dict | None = None,
        before: dict | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        conf = (config or {}).get("configurable", {})
        tid = conf.get("thread_id")
        if tid is None:
            return
        ns = str(conf.get("checkpoint_ns", ""))
        bucket = self.storage.get((str(tid), ns), {})
        recs = sorted(bucket.items(), key=lambda kv: -kv[1]["seq"])
        if before and before.get("configurable", {}).get("checkpoint_id"):
            before_id = before["configurable"]["checkpoint_id"]
            ids = [cid for cid, _ in recs]
            if before_id in ids:
                recs = recs[ids.index(before_id) + 1:]
            else:
                recs = []
        out: list[CheckpointTuple] = []
        for cid, rec in recs:
            md = rec["metadata"] or {}
            if filter:
                if not all(md.get(k) == v for k, v in filter.items()):
                    continue
            parent = rec["parent"]
            out.append(CheckpointTuple(
                config={"configurable": {"thread_id": str(tid), "checkpoint_ns": ns, "checkpoint_id": cid}},
                checkpoint=copy.deepcopy(rec["checkpoint"]),
                metadata=copy.deepcopy(md),
                parent_config=(
                    {"configurable": {"thread_id": str(tid), "checkpoint_ns": ns, "checkpoint_id": parent}}
                    if parent else None
                ),
            ))
            if limit is not None and len(out) >= limit:
                break
        yield from out

    def delete_thread(self, thread_id: str) -> None:
        for key in [k for k in self.storage if k[0] == str(thread_id)]:
            del self.storage[key]
        for key in [k for k in self.writes if k[0] == str(thread_id)]:
            del self.writes[key]


__all__ = ["InMemorySaver", "CheckpointTuple"]