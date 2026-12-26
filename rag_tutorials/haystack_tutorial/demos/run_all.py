#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demos/run_all.py —— 运行全部 32 个案例并与 outputs/expected/ 快照比对。

用法（在 haystack_tutorial 目录下）：
    .\\.venv\\Scripts\\python.exe demos\\run_all.py            # 逐个运行并打印结果
    .\\.venv\\Scripts\\python.exe demos\\run_all.py --check    # 运行 + 比对快照，任何不一致返回非 0
    .\\.venv\\Scripts\\python.exe demos\\run_all.py --update   # 重新生成全部快照
    .\\.venv\\Scripts\\python.exe demos\\run_all.py --check demo_1   # 只跑名字含 demo_1 的案例

若当前解释器导入不到 ``haystack`` 而 ``.venv\\Scripts\\python.exe`` 存在，会自动切到 .venv 解释器再跑。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

DEMOS = Path(__file__).resolve().parent
ROOT = DEMOS.parent
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
sys.path.insert(0, str(DEMOS))

from _support import normalize, snapshot_path  # noqa: E402


def _ensure_real_runtime() -> None:
    try:
        import haystack  # noqa: F401
        return
    except Exception:
        pass
    try:
        if VENV_PY.is_file() and Path(sys.executable).resolve() != VENV_PY.resolve():
            os.execv(str(VENV_PY), [str(VENV_PY), str(Path(__file__).resolve()), *sys.argv[1:]])
    except Exception:
        pass


_ensure_real_runtime()


def demo_files() -> list[Path]:
    files = sorted(DEMOS.glob("prelude_*.py")) + sorted(DEMOS.glob("demo_*.py"))
    return [f for f in files if not f.name.startswith("_")]


def run_one(path: Path) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run([sys.executable, str(path)], cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=300)
    out = proc.stdout
    if proc.returncode != 0:
        out += "\n--- STDERR ---\n" + proc.stderr
    return proc.returncode, normalize(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("only", nargs="*")
    args = ap.parse_args()

    files = demo_files()
    if args.only:
        files = [f for f in files if any(k in f.name for k in args.only)]
    passed = failed = 0
    for f in files:
        code, out = run_one(f)
        snap = snapshot_path(f.stem)
        if code != 0:
            failed += 1
            print(f"FAIL  {f.name}  (exit={code})")
            print(out[-2000:])
            continue
        if args.update:
            snap.parent.mkdir(parents=True, exist_ok=True)
            snap.write_text(out, encoding="utf-8")
            passed += 1
            print(f"WROTE {f.name}  ({len(out.splitlines())} lines)")
        elif args.check:
            expected = snap.read_text(encoding="utf-8") if snap.is_file() else None
            if expected is None:
                failed += 1
                print(f"MISS  {f.name}  (no snapshot at {snap.relative_to(ROOT)})")
            elif expected != out:
                failed += 1
                print(f"DIFF  {f.name}")
                exp_lines, got_lines = expected.splitlines(), out.splitlines()
                for i in range(max(len(exp_lines), len(got_lines))):
                    e = exp_lines[i] if i < len(exp_lines) else "<missing>"
                    g = got_lines[i] if i < len(got_lines) else "<missing>"
                    if e != g:
                        print(f"  first diff at line {i + 1}:\n    expected: {e!r}\n    actual:   {g!r}")
                        break
            else:
                passed += 1
                print(f"PASS  {f.name}")
        else:
            passed += 1
            print(f"OK    {f.name}  ({len(out.splitlines())} lines)")
    print(f"\n总结：{passed} 通过 / {failed} 失败 / 共 {len(files)} 个案例")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())