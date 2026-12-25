#!/usr/bin/env python3
"""demo_13 沙箱抽象：Provider 租约、引用计数、路径映射、只读挂载与越界拒绝。

LocalVirtualSandboxProvider(max_active=2)：同线程二次 acquire 复用租约并累加 refcount；
超过活跃上限抛 SandboxCapacityError；/mnt/skills 为只读挂载；虚拟路径经 mapper 映射
到线程物理目录，越出挂载根的路径被 SandboxPathError 拒绝。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.sandbox import (
    LocalVirtualSandboxProvider,
    SandboxCapacityError,
    SandboxPathError,
)


def main() -> None:
    provider = LocalVirtualSandboxProvider(max_active=2)

    stage("1. thread-a 两次 acquire：第二次复用同一租约，refcount=2")
    provider.acquire("thread-a")
    provider.acquire("thread-a")

    stage("2. thread-b 一次 acquire：占满 2 个活跃槽位")
    provider.acquire("thread-b")

    stage("3. thread-c acquire 触发容量上限")
    capacity_error = None
    try:
        provider.acquire("thread-c")
    except SandboxCapacityError as exc:
        capacity_error = {"type": "SandboxCapacityError", "message": str(exc)}

    sandbox = provider.get("thread-a")
    assert sandbox is not None

    stage("4. 虚拟路径 -> 线程物理目录映射")
    mapped_path = sandbox.mapper.to_physical("/mnt/user-data/workspace")

    stage("5. workspace 写读闭环")
    sandbox.write_file("/mnt/user-data/workspace/note.txt", "hello sandbox")
    readback = sandbox.read_file("/mnt/user-data/workspace/note.txt")

    stage("6. /mnt/skills 为只读挂载：写入被拒")
    readonly_error = None
    try:
        sandbox.write_file("/mnt/skills/evil.md", "intruder")
    except SandboxPathError as exc:
        readonly_error = {"type": "SandboxPathError", "message": str(exc)}

    stage("7. 路径穿越越界被拒")
    traversal_error = None
    try:
        sandbox.read_file("../../etc/passwd")
    except SandboxPathError as exc:
        traversal_error = {"type": "SandboxPathError", "message": str(exc)}

    stage("8. 释放租约：refcount 归零后标记 released")
    provider.release("thread-a")
    released_after_first = sandbox.released
    provider.release("thread-a")
    provider.release("thread-b")
    final_stats = provider.stats()
    released_after = {
        "thread_a_present": provider.get("thread-a") is not None,
        "thread_b_present": provider.get("thread-b") is not None,
        "sandbox_released": sandbox.released,
        "released_after_first_decrement": released_after_first,
    }

    finish(
        "demo_13_sandbox_lease",
        {
            "acquire_log": provider.acquire_log,
            "capacity_error": capacity_error,
            "mapped_path": mapped_path,
            "readback": readback,
            "readonly_error": readonly_error,
            "traversal_error": traversal_error,
            "final_stats": final_stats,
            "released_after": released_after,
        },
    )


if __name__ == "__main__":
    main()
