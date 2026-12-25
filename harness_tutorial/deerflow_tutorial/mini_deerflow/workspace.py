"""工作区变更记录：扫描、diff、产物清单与可审计摘要。

对应真实 DeerFlow 的 workspace_changes/{recorder,scanner,diff}.py 与 tools/artifact_registry.py。
离线版对内存沙箱的前后快照做确定性 diff，输出可放进 run metadata 的变更账本。
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from .sandbox import VirtualSandbox

OUTPUT_ROOT = "/mnt/user-data/outputs"


@dataclass
class FileChange:
    path: str
    kind: str  # added | modified | deleted
    bytes_before: int
    bytes_after: int
    diff_preview: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "kind": self.kind,
            "bytes_before": self.bytes_before,
            "bytes_after": self.bytes_after,
            "diff_preview": self.diff_preview,
        }


@dataclass
class ChangeLedger:
    thread_id: str
    changes: list[FileChange] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    fingerprint: str = ""

    def to_dict(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for change in self.changes:
            counts[change.kind] = counts.get(change.kind, 0) + 1
        return {
            "thread_id": self.thread_id,
            "summary": {"total": len(self.changes), "by_kind": dict(sorted(counts.items()))},
            "changes": [c.to_dict() for c in self.changes],
            "artifacts": list(self.artifacts),
            "fingerprint": self.fingerprint,
        }


class WorkspaceChangeRecorder:
    def __init__(self, *, diff_preview_chars: int = 500) -> None:
        self.diff_preview_chars = diff_preview_chars
        self._before: dict[str, str] = {}
        self._thread_id = ""

    def begin(self, thread_id: str, sandbox: VirtualSandbox) -> None:
        self._thread_id = thread_id
        self._before = copy.deepcopy(sandbox.files)

    def finish(self, sandbox: VirtualSandbox) -> ChangeLedger:
        after = sandbox.files
        before = self._before
        changes: list[FileChange] = []
        for path in sorted(set(before) | set(after)):
            if path not in before:
                text = after[path]
                diff = "\n".join(
                    difflib.unified_diff([], text.splitlines(), fromfile="/dev/null", tofile=path, lineterm="")
                )[: self.diff_preview_chars]
                changes.append(FileChange(path, "added", 0, len(text.encode("utf-8")), diff))
            elif path not in after:
                changes.append(FileChange(path, "deleted", len(before[path].encode("utf-8")), 0, ""))
            elif before[path] != after[path]:
                diff = "\n".join(
                    difflib.unified_diff(
                        before[path].splitlines(),
                        after[path].splitlines(),
                        fromfile=path,
                        tofile=path,
                        lineterm="",
                    )
                )[: self.diff_preview_chars]
                changes.append(
                    FileChange(
                        path,
                        "modified",
                        len(before[path].encode("utf-8")),
                        len(after[path].encode("utf-8")),
                        diff,
                    )
                )
        artifacts = sorted(p for p in after if p.startswith(OUTPUT_ROOT + "/"))
        raw = json.dumps(
            [(c.path, c.kind, len(after.get(c.path, "").encode("utf-8"))) for c in changes],
            ensure_ascii=False,
            sort_keys=True,
        )
        fingerprint = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        return ChangeLedger(thread_id=self._thread_id, changes=changes, artifacts=artifacts, fingerprint=fingerprint)