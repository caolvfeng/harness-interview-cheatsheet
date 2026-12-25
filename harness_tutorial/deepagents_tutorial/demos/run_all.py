"""顺序运行 16 个 demo 与综合案例，写入/比对 outputs/expected 文本快照。

用法：
    python demos/run_all.py           # 生成快照
    python demos/run_all.py --check   # 逐字比对快照（随机值已归一化）
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMOS_DIR = ROOT / "demos"
EXPECTED_DIR = ROOT / "outputs" / "expected"

DEMOS = [
    "demo_01_assembly_trace.py",
    "demo_02_state_files.py",
    "demo_03_filesystem_backend.py",
    "demo_04_composite_routing.py",
    "demo_05_permissions.py",
    "demo_06_summarization_offload.py",
    "demo_07_tool_output_slimming.py",
    "demo_08_planning_todo.py",
    "demo_09_subagent_isolated.py",
    "demo_10_subagent_fork.py",
    "demo_11_rubric_revision.py",
    "demo_12_skills_disclosure.py",
    "demo_13_memory_inject.py",
    "demo_14_custom_middleware.py",
    "demo_15_hitl_resume.py",
    "demo_16_mcp_tools.py",
    "capstone_long_task.py",
]


def normalize(text: str) -> str:
    text = re.sub(r"session_[0-9a-f]{32}", "session_<ID>", text)
    text = re.sub(r"/tmp/[^\s'\"，。]+", "/tmp/<TMP>", text)
    text = re.sub(r"0x[0-9a-fA-F]+", "0x<ADDR>", text)
    text = re.sub(r"'modified_at': '[^']+'", "'modified_at': '<TS>'", text)
    text = text.replace("\r\n", "\n")
    return "\n".join(line.rstrip() for line in text.strip().splitlines()) + "\n"


def run_demo(name: str) -> str:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["LANGSMITH_TRACING"] = "false"
    env["LANGCHAIN_TRACING_V2"] = "false"
    env["LANGCHAIN_TRACING"] = "false"
    proc = subprocess.run(
        [sys.executable, str(DEMOS_DIR / name)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"{name} 退出码 {proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return normalize(proc.stdout)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    EXPECTED_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    for name in DEMOS:
        stem = name.removesuffix(".py")
        try:
            actual = run_demo(name)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{stem}: RUN_FAILED {exc}")
            print(f"[RUN_FAILED] {stem}")
            continue
        target = EXPECTED_DIR / f"{stem}.txt"
        if args.check:
            if not target.exists():
                failures.append(f"{stem}: 缺少快照 {target}")
                print(f"[MISSING] {stem}")
                continue
            expected = target.read_text(encoding="utf-8")
            if actual != expected:
                failures.append(f"{stem}: 输出与快照不一致")
                print(f"[DIFF] {stem}")
                print("--- expected ---")
                print(expected)
                print("--- actual ---")
                print(actual)
            else:
                print(f"[PASS] {stem}")
        else:
            target.write_text(actual, encoding="utf-8", newline="\n")
            print(f"[WRITE] {stem} -> {target.relative_to(ROOT)}")
    if args.check and failures:
        print("\n失败项：")
        for item in failures:
            print("-", item)
        return 1
    if not args.check:
        print(f"\n已生成 {len(DEMOS)} 份快照。")
    else:
        print(f"\n全部 {len(DEMOS)} 份快照比对通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())