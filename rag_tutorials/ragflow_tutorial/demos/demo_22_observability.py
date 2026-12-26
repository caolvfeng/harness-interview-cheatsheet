# -*- coding: utf-8 -*-
"""第 22 章 可观测与运维：从 db.stats() / engine.stats() / chunk_stats 汇总一份
「运维监控快照」；在固定 NOW 整数常量下计算任务完成率与慢任务（运行中且 elapsed 超阈值），
并汇总失败任务的 progress_msg。全程不读系统时间、不使用 random。

真实锚点：internal/observability/ingestion_log.go（commit 229eb4dc，摄取日志与耗时统计）
与 internal/observability/granularity_builders.go（指标粒度聚合）；任务进度字段对应
internal/entity/document.go 的 progress / progress_msg。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import TaskStatus, chunk_stats

NOW = 1000
SLOW_THRESHOLD = 500


def _seed_tasks(db) -> None:
    """在真实任务上写入固定进度与状态，构造运维监控样本。"""
    doc_ids = [doc.id for doc in db.docs.values()]
    samples = [
        (TaskStatus.DONE.value, 100, 1.0, ""),
        (TaskStatus.RUNNING.value, 200, 0.4, ""),
        (TaskStatus.RUNNING.value, 50, 0.9, ""),
        (TaskStatus.FAIL.value, 300, 0.0, "分块为空：表格串行"),
        (TaskStatus.RUNNING.value, 800, 0.6, ""),
    ]
    for status, begin_at, progress, msg in samples:
        task = db.create_task(doc_ids[0] if doc_ids else "doc-0001", task_type="parse")
        task.status = status
        task.begin_at = begin_at
        task.progress = progress
        task.progress_msg = msg


def main() -> None:
    fx = S.build_fixture()
    db, engine = fx.db, fx.engine
    _seed_tasks(db)

    tasks = sorted(db.tasks.values(), key=lambda t: t.id)
    total = len(tasks)
    done = sum(1 for t in tasks if t.status == TaskStatus.DONE.value)
    completion_rate = round(done / total, 4) if total else 0.0

    slow = [
        {"task_id": t.id, "begin_at": t.begin_at, "elapsed": NOW - t.begin_at, "progress": t.progress}
        for t in tasks
        if t.status == TaskStatus.RUNNING.value and NOW - t.begin_at > SLOW_THRESHOLD
    ]
    failed = [
        {"task_id": t.id, "progress_msg": t.progress_msg}
        for t in tasks if t.status == TaskStatus.FAIL.value
    ]

    snapshot = {
        "db": db.stats(),
        "engine": engine.stats(),
        "chunks": chunk_stats(fx.chunks),
        "tasks": {
            "total": total,
            "done": done,
            "completion_rate": completion_rate,
            "slow_threshold_sec": SLOW_THRESHOLD,
            "slow": slow,
            "failed": failed,
        },
    }
    print(S.section("运维监控快照（固定 now=1000）"))
    print(S.dumps(snapshot))

    print(S.section("任务明细"))
    for t in tasks:
        print(S.kv(t.id, {"status": t.status, "progress": t.progress, "progress_msg": t.progress_msg}))


if __name__ == "__main__":
    main()
