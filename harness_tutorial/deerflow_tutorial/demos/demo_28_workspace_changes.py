"""demo_28 工作区变更：Recorder 扫描前后快照、diff、产物清单与指纹稳定性。

要点：
- begin 前已存在的文件计入基线；begin 后新增 outputs/final.md、修改 workspace 文件、删除临时文件。
- finish 产出 ledger（summary/changes/artifacts/fingerprint）。
- 两次无变更 recorder 的空账本指纹稳定一致（noop_fingerprint_stable）；它与本次有 3 处变更的 fingerprint 不同，是预期行为。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import VirtualSandbox, WorkspaceChangeRecorder


def main() -> None:
    stage("构造基线文件（begin 前已存在）")
    sandbox = VirtualSandbox("thread-28")
    sandbox.write_file("/mnt/user-data/workspace/notes.md", "# 初始笔记\n原始内容\n")
    sandbox.write_file("/mnt/user-data/workspace/temp.tmp", "临时内容\n")

    recorder = WorkspaceChangeRecorder()
    recorder.begin("thread-28", sandbox)

    stage("begin 后：新增产物、修改已有文件、删除临时文件")
    sandbox.write_file(
        "/mnt/user-data/outputs/final.md",
        "# 研究结论\n结论：成本 Agent 分三阶段落地。\n证据：内部 BOM 测算流程。\n",
    )
    sandbox.write_file(
        "/mnt/user-data/workspace/notes.md",
        "# 初始笔记\n补充：第二阶段接供应商报价分析。\n",
    )
    sandbox.delete("/mnt/user-data/workspace/temp.tmp")

    ledger = recorder.finish(sandbox)
    summary = ledger.to_dict()["summary"]
    changes = [
        {
            "path": c.path,
            "kind": c.kind,
            "bytes_before": c.bytes_before,
            "bytes_after": c.bytes_after,
            "diff_preview": c.diff_preview[:160],
        }
        for c in ledger.changes
    ]
    artifacts = ledger.artifacts
    fingerprint = ledger.fingerprint
    print(f"summary={summary} artifacts={artifacts}")

    stage("无变更场景：连续两个空 recorder 指纹稳定")
    recorder2 = WorkspaceChangeRecorder()
    recorder2.begin("thread-28", sandbox)
    ledger2 = recorder2.finish(sandbox)
    recorder3 = WorkspaceChangeRecorder()
    recorder3.begin("thread-28", sandbox)
    ledger3 = recorder3.finish(sandbox)
    noop_fingerprint = ledger2.fingerprint
    noop_fingerprint_stable = ledger2.fingerprint == ledger3.fingerprint
    print(f"fingerprint={fingerprint} noop_fingerprint={noop_fingerprint} stable={noop_fingerprint_stable}")

    finish(
        "demo_28_workspace_changes",
        {
            "summary": summary,
            "changes": changes,
            "artifacts": artifacts,
            "fingerprint": fingerprint,
            "noop_fingerprint": noop_fingerprint,
            "noop_fingerprint_stable": noop_fingerprint_stable,
        },
    )


if __name__ == "__main__":
    main()
