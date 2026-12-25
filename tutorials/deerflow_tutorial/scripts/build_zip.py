#!/usr/bin/env python3
"""打包源码：DeerFlow教程_源码.zip（含 mini、demos、tests、snapshots、word 与 docx）。"""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "DeerFlow教程_源码.zip"
INCLUDE_DIRS = ["mini_deerflow", "demos", "tests", "snapshots", "scripts", "word", "docs"]
INCLUDE_FILES = [
    "README.md",
    "requirements_docx.txt",
    "docs/outline.md",
    "docs/real_source_map.md",
]
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", ".mypy_cache"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}
EXCLUDE_FILES = {"snapshots/INDEX.json"}  # 本地生成产物，不入包


def should_skip(path: Path) -> bool:
    return (
        any(part in EXCLUDE_PARTS for part in path.parts)
        or path.suffix in EXCLUDE_SUFFIXES
        or path.as_posix() in EXCLUDE_FILES
    )


def main() -> int:
    files: list[Path] = []
    for name in INCLUDE_FILES:
        p = ROOT / name
        if p.is_file():
            files.append(p)
    for d in INCLUDE_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and not should_skip(p.relative_to(ROOT)):
                files.append(p)
    for p in sorted(ROOT.glob("*.docx")):
        if p.is_file():
            files.append(p)
    unique = sorted(set(files), key=lambda p: p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in unique:
            zf.write(p, arcname=p.relative_to(ROOT).as_posix())
    size_kb = OUT.stat().st_size / 1024
    print(f"已生成：{OUT}（{len(unique)} 个文件，{size_kb:.1f} KB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())