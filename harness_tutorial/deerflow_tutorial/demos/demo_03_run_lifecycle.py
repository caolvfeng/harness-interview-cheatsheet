"""3. Run 生命周期：RunManager 状态机、事件类型与线程 run 列表。

覆盖四种典型路径：成功完成、runner 抛异常失败、执行前取消、runner 内检查
ctx.cancelled；展示 RunRecord 状态、事件类型序列与线程维度的 run 列表。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import RunManager, RunStatus


def main() -> None:
    manager = RunManager()

    stage("成功 run")
    ok = manager.run_sync("t-lifecycle", "正常任务", lambda ctx: "成功输出")

    stage("失败 run：runner 抛异常")

    def boom(ctx) -> str:
        raise RuntimeError("boom")

    failed = manager.run_sync("t-lifecycle", "出错任务", boom)

    stage("先 cancel 再 execute：runner 内检查 ctx.cancelled")
    record = manager.create_run("t-lifecycle", "将被取消的任务")
    manager.cancel(record.run_id)

    def canceller(ctx):
        if ctx.cancelled:
            return {"status": RunStatus.CANCELLED, "output": "已在执行前取消"}
        return "不应执行"

    cancelled = manager.execute(record.run_id, canceller)

    all_runs = [ok, failed, cancelled]
    runs = [
        {
            "run_id": r.run_id,
            "status": r.status,
            "error_code": (r.error or {}).get("code"),
            "output": r.output,
            "finished_seq": r.finished_seq,
        }
        for r in all_runs
    ]

    event_types: list[str] = []
    for r in all_runs:
        event_types.extend(manager.store.types(r.run_id))

    thread_runs = [
        {"thread": thread, "run_ids": run_ids}
        for thread, run_ids in sorted(manager.thread_runs.items())
    ]

    finish(
        "demo_03_run_lifecycle",
        {
            "runs": runs,
            "event_types": event_types,
            "thread_runs": thread_runs,
        },
    )


if __name__ == "__main__":
    main()
