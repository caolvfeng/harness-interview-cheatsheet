#!/usr/bin/env python3
"""刷新全部 demo 快照，并生成 snapshots/INDEX.json。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMOS = ROOT / "demos"
SNAPSHOTS = ROOT / "snapshots"


def main() -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["DEERFLOW_UPDATE_SNAPSHOTS"] = "1"
    files = sorted(DEMOS.glob("prelude_*.py")) + sorted(DEMOS.glob("demo_*.py"))
    files = [p for p in files if p.name not in {"_common.py", "run_all.py"}]
    for path in files:
        proc = subprocess.run([sys.executable, str(path)], cwd=str(ROOT), env=env, text=True, capture_output=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            print(f"[FAIL] {path.name}\n{proc.stdout[-1200:]}\n{proc.stderr[-2500:]}")
            return 1
        print(f"[OK] {path.name}")
    entries = []
    for path in files:
        snap = SNAPSHOTS / f"{path.stem}.json"
        if not snap.exists():
            print(f"[FAIL] 缺少快照：{snap.name}")
            return 1
        doc = json.loads(snap.read_text(encoding="utf-8"))
        entries.append({"demo": path.stem, "snapshot": snap.name, "schema": doc.get("schema"), "bytes": snap.stat().st_size})
    index = {"schema": "deerflow-snapshot-index/v1", "count": len(entries), "entries": entries}
    (SNAPSHOTS / "INDEX.json").write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"已刷新 {len(entries)} 份快照并写入 snapshots/INDEX.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())