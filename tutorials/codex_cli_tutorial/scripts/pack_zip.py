#!/usr/bin/env python3
"""把教程源码与讲义数据打包成 Codex_CLI教程_源码.zip（只用标准库）。

用法：python scripts/pack_zip.py
产物：项目根目录 Codex_CLI教程_源码.zip
包内顶层目录为 codex_cli_tutorial/，含：
  mini_codex/、demos/、scripts/、tests/、outputs/expected/、word/（build_word.py / chapters / notes）、
  package.json、tsconfig.json、README.md、OUTLINE.md、requirements_docx.txt
不含：_refs/（真实 codex 只读基线）、docx 二进制、__pycache__、审查报告与诊断脚本。
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Codex_CLI教程_源码.zip"
TOP = "codex_cli_tutorial"

INCLUDE_DIRS = ["mini_codex", "demos", "scripts", "tests", "word"]
INCLUDE_FILES = ["package.json", "tsconfig.json", "README.md", "OUTLINE.md", "requirements_docx.txt"]
INCLUDE_SUBDIRS = {"outputs": ["expected"]}
EXCLUDE_NAMES = {"__pycache__", ".DS_Store"}
EXCLUDE_SUFFIXES = {".pyc", ".docx", ".zip"}
EXCLUDE_PREFIXES = ("_diag",)


def collect():
    items: list[Path] = []
    for name in INCLUDE_FILES:
        path = ROOT / name
        if not path.exists():
            sys.exit(f"缺少文件：{name}")
        items.append(path)
    for dirname in INCLUDE_DIRS:
        base = ROOT / dirname
        if not base.is_dir():
            sys.exit(f"缺少目录：{dirname}")
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            if any(part in EXCLUDE_NAMES for part in path.parts):
                continue
            if path.suffix in EXCLUDE_SUFFIXES:
                continue
            if path.name.startswith(EXCLUDE_PREFIXES):
                continue
            items.append(path)
    for parent, subdirs in INCLUDE_SUBDIRS.items():
        for sub in subdirs:
            base = ROOT / parent / sub
            if not base.is_dir():
                sys.exit(f"缺少目录：{parent}/{sub}")
            for path in sorted(base.rglob("*")):
                if path.is_file():
                    items.append(path)
    return items


def main() -> int:
    items = collect()
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in items:
            arcname = f"{TOP}/{path.relative_to(ROOT).as_posix()}"
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 24, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    print(f"写入：{OUT.name}（{len(items)} 个文件，{OUT.stat().st_size / 1024:.1f} KB）")
    print(f"sha256：{digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())