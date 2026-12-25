#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 word/content/*.md 里的 include 指令：文件存在、行号合法、区间不超过上限。

用法：
    python word/check_includes.py                 # 检查全部 md
    python word/check_includes.py word/content/03_p3.md
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REAL_SRC = Path(r"D:\日常办公\harness-tutorial\_refs\hermes-agent")
INCLUDE = re.compile(r"^\{\{include:([^}#]+?)(?:#L(\d+)-L(\d+))?\}\}$")
MAX_SPAN = 70


def check_file(md: Path) -> tuple[int, int, list[str]]:
    errors: list[str] = []
    count = total_lines = 0
    lines = md.read_text(encoding="utf-8").splitlines()
    for no, line in enumerate(lines, 1):
        s = line.strip()
        if not s.startswith("{{include:"):
            continue
        m = INCLUDE.match(s)
        if not m:
            errors.append(f"{md.name}:{no} 指令格式错误: {s}")
            continue
        count += 1
        rel, a, b = m.group(1).strip(), m.group(2), m.group(3)
        target = (REAL_SRC / rel[len("real:"):]) if rel.startswith("real:") else (ROOT / rel)
        if not target.is_file():
            errors.append(f"{md.name}:{no} 文件不存在: {target}")
            continue
        total = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
        if a and b:
            a, b = int(a), int(b)
            if a < 1 or b > total or a > b:
                errors.append(f"{md.name}:{no} 行号越界: {rel}#L{a}-L{b}（文件共 {total} 行）")
                continue
            span = b - a + 1
            if span > MAX_SPAN:
                errors.append(f"{md.name}:{no} 区间过长: {span} 行 > {MAX_SPAN}（{rel}#L{a}-L{b}）")
            total_lines += span
        else:
            if total > MAX_SPAN:
                errors.append(f"{md.name}:{no} 整文件 include 过长: {total} 行 > {MAX_SPAN}（{rel}）")
            total_lines += total
    return count, total_lines, errors


def main() -> int:
    files = [Path(a) for a in sys.argv[1:]] or sorted((ROOT / "word" / "content").glob("*.md"))
    all_errors: list[str] = []
    for md in files:
        count, total, errors = check_file(md)
        status = "OK  " if not errors else "FAIL"
        print(f"{status} {md.name}: include {count} 条，代码 {total} 行，错误 {len(errors)}")
        for e in errors:
            print("    -", e)
        all_errors.extend(errors)
    if all_errors:
        print(f"\n共 {len(all_errors)} 个错误")
        return 1
    print("\n全部 include 合法")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())