#!/usr/bin/env python3
"""运行全部 32 个 demo；--update 刷新快照，--check 全量校验（默认）。"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMOS = ROOT / "demos"


def demo_files() -> list[Path]:
    files = sorted(DEMOS.glob("prelude_*.py")) + sorted(DEMOS.glob("demo_*.py"))
    return [p for p in files if p.name not in {"_common.py", "run_all.py"}]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true", help="刷新快照")
    parser.add_argument("--check", action="store_true", help="校验快照（默认）")
    args = parser.parse_args()
    files = demo_files()
    if len(files) != 32:
        print(f"[FAIL] 期望 32 个 demo，实际 {len(files)} 个")
        return 1
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    if args.update:
        env["DEERFLOW_UPDATE_SNAPSHOTS"] = "1"
    else:
        env.pop("DEERFLOW_UPDATE_SNAPSHOTS", None)
    failed: list[str] = []
    started = time.perf_counter()
    for path in files:
        proc = subprocess.run(
            [sys.executable, str(path)],
            cwd=str(ROOT),
            env=env,
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode == 0:
            print(f"[PASS] {path.name}")
        else:
            print(f"[FAIL] {path.name}")
            print(proc.stdout[-1500:])
            print(proc.stderr[-2500:])
            failed.append(path.name)
    elapsed = time.perf_counter() - started
    print(f"\n{len(files) - len(failed)}/{len(files)} demos passed in {elapsed:.2f}s")
    if failed:
        print("failed: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())