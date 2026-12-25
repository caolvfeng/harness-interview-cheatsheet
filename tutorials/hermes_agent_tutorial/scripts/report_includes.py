#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 word/content/*.md 里每条 include 抽成一份“上下文摘要”，供人工/审校对照：
   md 文件:行 → 前一段文字的首句 | include 目标 → 实际被引用代码的首行/末行/首几个符号。

用法：python scripts/report_includes.py [输出路径]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REAL_SRC = Path(r"D:\日常办公\harness-tutorial\_refs\hermes-agent")
CONTENT = ROOT / "word" / "content"
INCLUDE = re.compile(r"^\{\{include:([^}#]+?)(?:#L(\d+)-L(\d+))?\}\}$")


def snippet_lines(rel: str, a: int | None, b: int | None) -> list[str]:
    path = (REAL_SRC / rel[len("real:"):]) if rel.startswith("real:") else (ROOT / rel)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if a and b:
        return lines[a - 1:b]
    return lines


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else (ROOT / "outputs" / "_work" / "include_report.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    buf: list[str] = []
    total = 0
    for md in sorted(CONTENT.glob("*.md")):
        md_lines = md.read_text(encoding="utf-8").splitlines()
        for no, line in enumerate(md_lines, 1):
            m = INCLUDE.match(line.strip())
            if not m:
                continue
            total += 1
            rel, a, b = m.group(1).strip(), m.group(2), m.group(3)
            # 往前找最近 3 行非空文字
            before = [x.strip() for x in md_lines[max(0, no - 6):no - 1] if x.strip() and not x.strip().startswith("{{include:")][-3:]
            # 往后找最近 2 行非空文字
            after = [x.strip() for x in md_lines[no:no + 4] if x.strip()][:2]
            body = snippet_lines(rel, int(a) if a else None, int(b) if b else None)
            first = body[0].strip()[:90] if body else ""
            last = body[-1].strip()[:90] if body else ""
            buf.append(f"[{md.name}:{no}] include {rel}#L{a}-L{b}  ({len(body)} 行)")
            buf.append(f"  前文: {' / '.join(x[:90] for x in before)}")
            buf.append(f"  代码首行: {first}")
            buf.append(f"  代码末行: {last}")
            buf.append(f"  后文: {' / '.join(x[:70] for x in after)}")
            buf.append("")
    out.write_text("\n".join(buf), encoding="utf-8")
    print(f"共 {total} 条 include，报告写入 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())