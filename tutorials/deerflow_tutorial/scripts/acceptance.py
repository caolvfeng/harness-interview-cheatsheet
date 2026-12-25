#!/usr/bin/env python3
"""一键验收：demo 数量与快照、unittest、include、docx 结构（不重建 docx）。"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCX = ROOT / "DeerFlow_工程化教程_基于真实deer-flow与mini_deerflow源码.docx"
ZIP = ROOT / "DeerFlow教程_源码.zip"


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True, encoding="utf-8", errors="replace")


def count_assertions() -> tuple[int, int]:
    methods = 0
    asserts = 0
    for p in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                asserts += 1
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr.startswith("assert"):
                asserts += 1
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                methods += 1
    return methods, asserts


def main() -> int:
    report: dict = {}
    demos = [p for p in sorted((ROOT / "demos").glob("*.py")) if p.name not in {"_common.py", "run_all.py"}]
    snaps = [p for p in sorted((ROOT / "snapshots").glob("*.json")) if p.name != "INDEX.json"]
    tests = sorted((ROOT / "tests").glob("test_*.py"))
    report["demos"] = len(demos)
    report["snapshots"] = len(snaps)
    report["test_files"] = len(tests)
    methods, asserts = count_assertions()
    report["methods"] = methods
    report["assertions"] = asserts
    failures: list[str] = []

    if len(demos) != 32:
        failures.append(f"demo 数量 {len(demos)} != 32")
    if len(snaps) != 32:
        failures.append(f"快照数量 {len(snaps)} != 32")
    if len(tests) != 13:
        failures.append(f"测试文件数量 {len(tests)} != 13")

    proc = run([sys.executable, "demos/run_all.py", "--check"])
    report["demos_ok"] = proc.returncode == 0
    m = re.search(r"(\d+)/(\d+) demos passed", proc.stdout)
    report["demos_output"] = m.group(0) if m else proc.stdout[-200:]
    if proc.returncode != 0:
        failures.append("demos run_all --check 失败")

    proc = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"])
    m = re.search(r"Ran (\d+) tests?", proc.stderr + proc.stdout)
    report["tests_ran"] = int(m.group(1)) if m else None
    report["tests_ok"] = proc.returncode == 0
    if proc.returncode != 0:
        failures.append("unittest 失败")

    proc = run([sys.executable, "scripts/check_includes.py"])
    report["includes_ok"] = proc.returncode == 0
    report["includes_output"] = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    if proc.returncode != 0:
        failures.append("include 校验失败")

    report["docx_exists"] = DOCX.exists()
    report["docx_kb"] = round(DOCX.stat().st_size / 1024, 1) if DOCX.exists() else 0
    if DOCX.exists() and "python-docx" not in sys.modules:
        try:
            from docx import Document

            doc = Document(DOCX)
            h1 = [p.text for p in doc.paragraphs if p.style.name == "Heading 1"]
            h2 = [p.text for p in doc.paragraphs if p.style.name == "Heading 2"]
            report["docx_h1"] = len(h1)
            report["docx_h2"] = len(h2)
            report["docx_paragraphs"] = len(doc.paragraphs)
            report["docx_tables"] = len(doc.tables)
            chapters = [t for t in h2 if t.startswith("第 ") and "章" in t]
            report["docx_chapters"] = len(chapters)
            if len(chapters) != 31:
                failures.append(f"docx 章数 {len(chapters)} != 31")
            if len([t for t in h2 if t.startswith("附录 ")]) != 5:
                failures.append("docx 附录不是 5 个")
        except Exception as exc:  # pragma: no cover
            failures.append(f"docx 解析失败：{exc}")
    elif not DOCX.exists():
        failures.append("docx 不存在")

    report["zip_exists"] = ZIP.exists()
    if ZIP.exists():
        with zipfile.ZipFile(ZIP) as zf:
            names = zf.namelist()
            report["zip_entries"] = len(names)
            report["zip_bad_entries"] = [n for n in names if "__pycache__" in n or n.endswith(".pyc")]

    report["failures"] = failures
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())