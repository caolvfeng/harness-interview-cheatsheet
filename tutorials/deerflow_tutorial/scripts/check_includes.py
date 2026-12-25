#!/usr/bin/env python3
"""校验 word/content/*.md 中所有 {{include:...}} 指令可解析且行号不越界。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "word"))
from build_word import expand_include  # noqa: E402

PATTERN = re.compile(r"^\s*\{\{include:")


def main() -> int:
    content = ROOT / "word" / "content"
    files = sorted(content.glob("*.md"))
    errors: list[str] = []
    total = 0
    for path in files:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if PATTERN.match(line):
                total += 1
                try:
                    expand_include(line.strip())
                except Exception as exc:
                    errors.append(f"{path.name}:{lineno}: {exc}")
    if errors:
        print(f"[FAIL] {len(errors)} / {total} 个 include 失败：")
        for e in errors:
            print("  " + e)
        return 1
    print(f"[OK] {len(files)} 个内容文件，{total} 个 include 全部可解析")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())