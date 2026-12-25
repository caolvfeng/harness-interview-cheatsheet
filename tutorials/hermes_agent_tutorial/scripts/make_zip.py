#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 hermes_agent_tutorial 打包成「Hermes教程_源码.zip」（排除 .venv / __pycache__ / outputs/_work / zip 自身）。"""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Hermes教程_源码.zip"
EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".venv", "venv", "_work", ".git", ".curator_backups", ".archive"}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".docx", ".zip"}


def main() -> None:
    count = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(ROOT.rglob("*")):
            if path.is_dir():
                continue
            rel = path.relative_to(ROOT)
            parts = set(rel.parts[:-1])
            if parts & EXCLUDE_DIRS:
                continue
            if path.suffix in EXCLUDE_SUFFIX and path.name != "requirements.txt":
                continue
            if path.name == "run_all.py.bak":
                continue
            zf.write(path, arcname=str(Path("hermes_agent_tutorial") / rel).replace("\\", "/"))
            count += 1
    print(f"已生成：{OUT}（{count} 个文件，{OUT.stat().st_size / 1024:.1f} KB）")


if __name__ == "__main__":
    main()