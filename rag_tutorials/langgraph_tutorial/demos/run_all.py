# -*- coding: utf-8 -*-
r"""demos/run_all.py —— 运行全部案例并比对/刷新确定性快照。

用法（在 langgraph_tutorial 目录下）：
    .\.venv\Scripts\python.exe demos\run_all.py            # 等价 --check
    .\.venv\Scripts\python.exe demos\run_all.py --check    # 逐个运行并与 outputs/expected/<stem>.txt 比对
    .\.venv\Scripts\python.exe demos\run_all.py --update   # 运行并把输出写入 outputs/expected/<stem>.txt
    .\.venv\Scripts\python.exe demos\run_all.py --only demo_07   # 只跑名字包含 demo_07 的案例
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXPECTED = ROOT / "outputs" / "expected"

sys.path.insert(0, str(HERE))
from _support import normalize, snapshot_path  # noqa: E402


def discover(only: str | None) -> list[Path]:
    files = sorted(p for p in HERE.glob("*.py") if not p.name.startswith("_") and p.name != "run_all.py")
    if only:
        files = [p for p in files if only in p.name]
    return files


def run_one(path: Path) -> tuple[int, str, float]:
    t0 = time.perf_counter()
    env = dict(**__import__("os").environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["LANGCHAIN_TRACING_V2"] = "false"
    env["LANGSMITH_TRACING"] = "false"
    env["LANGCHAIN_API_KEY"] = ""
    env.setdefault("LANGCHAIN_TRACING_V2", "false")
    env.setdefault("LANGSMITH_TRACING", "false")
    proc = subprocess.run([sys.executable, str(path)], cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    out = proc.stdout
    if proc.stderr.strip():
        out = out + ("\n[stderr]\n" + proc.stderr if out else "[stderr]\n" + proc.stderr)
    return proc.returncode, normalize(out), time.perf_counter() - t0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--only", default=None)
    args = ap.parse_args()
    update = args.update and not args.check
    EXPECTED.mkdir(parents=True, exist_ok=True)
    files = discover(args.only)
    if not files:
        print("没有找到案例文件")
        return 1
    passed = failed = 0
    for path in files:
        code, out, elapsed = run_one(path)
        snap = snapshot_path(path.stem)
        if update:
            snap.write_text(out, encoding="utf-8")
            ok = code == 0
            status = "UPDATED" if ok else "FAIL(exit)"
        else:
            if code != 0:
                ok = False
                status = "FAIL(exit)"
            elif not snap.exists():
                ok = False
                status = "FAIL(no snapshot)"
            else:
                exp = snap.read_text(encoding="utf-8")
                ok = out == exp
                status = "PASS  " if ok else "FAIL(diff)"
        if code != 0:
            print(f"{status} {path.name} (exit={code}, {elapsed:.1f}s)")
            print(out[-1500:])
        elif not ok and not update and snap.exists():
            exp = snap.read_text(encoding="utf-8")
            import difflib
            diff = list(difflib.unified_diff(exp.splitlines(), out.splitlines(), "expected", "actual", lineterm=""))
            print(f"{status} {path.name} (exit={code}, {elapsed:.1f}s)")
            for line in diff[:40]:
                print("    " + line)
        else:
            print(f"{status} {path.name} ({elapsed:.1f}s)")
        passed += ok
        failed += (not ok)
    print(f"\n总结：{passed} 通过 / {failed} 失败 / 共 {len(files)} 个案例")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())