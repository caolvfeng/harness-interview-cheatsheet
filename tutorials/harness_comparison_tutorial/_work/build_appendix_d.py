#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 27 章正文抽取“一句话带走 / 自测 / 面试”生成 source/appendix_d.md。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source"

ORDER = ["ch00_1", "ch00_2", "ch00_3", "ch00_4", "ch00_5",
         "ch01_1", "ch01_2", "ch01_3", "ch01_4", "ch01_5",
         "ch02_1", "ch02_2", "ch02_3", "ch02_4",
         "ch03_1", "ch03_2", "ch03_3", "ch03_4", "ch03_5",
         "ch04_1", "ch04_2", "ch04_3", "ch04_4",
         "ch05_1", "ch05_2", "ch05_3", "ch05_4"]


def extract(name: str):
    t = (SRC / f"{name}.md").read_text(encoding="utf-8")
    lines = t.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else name
    i7 = None
    for i, ln in enumerate(lines):
        if ln.startswith("## 7."):
            i7 = i
            break
    block = "\n".join(lines[i7:]) if i7 is not None else t

    def grab(pat, flags=re.S):
        m = re.search(pat, block, flags)
        return m.group(1).strip() if m else ""

    take = grab(r"\*\*一句话带走\*\*\s*[：:]\s*(.+?)(?:\n\s*\n|\n\*\*|\n>|\Z)")
    zice = grab(r"\*\*自测\s*1\*\*\s*[：:]\s*(.+?)(?=\n\*\*参考答案|\Z)")
    ans = grab(r"\*\*参考答案\*\*\s*[：:]\s*(.+?)(?=\n\*\*面试|\n\*\*自测|\n>|\Z)")
    mianshi = grab(r"\*\*(?:面试\s*1|面试|面试题\s*1)[^*]*\*\*\s*[：:]?\s*(.+?)(?=\n\*\*答题要点|\Z)")
    yaodian = grab(r"\*\*答题要点\*\*\s*[：:]?\s*(.+?)(?=\n>|\Z)")
    return title, take, zice, ans, mianshi, yaodian


def main():
    out = ["# 附录 D　27 章自测与面试题速查", "",
           "> 本附录由 27 章正文自动抽取：每章一行“一句话带走”，外加自测题与面试题的题面和要点，供复习自查与面试前速刷。答案的完整讲述回正文对应章。", ""]
    miss = 0
    for name in ORDER:
        if not (SRC / f"{name}.md").is_file():
            continue
        title, take, zice, ans, mianshi, yaodian = extract(name)
        out.append(f"## {title}")
        out.append("")
        if take:
            out.append(f"- **一句话带走**：{take}")
        if zice:
            out.append(f"- **自测**：{zice}")
            if ans:
                out.append(f"  - 参考答案：{ans}")
        if mianshi:
            items = [x.strip() for x in re.split(r"\n\s*[-–•]\s*", "\n" + mianshi) if x.strip()]
            out.append(f"- **面试**：{items[0]}")
            for x in items[1:]:
                out.append(f"  - {x}")
            if yaodian:
                out.append(f"  - 答题要点：{yaodian}")
        out.append("")
        if not (take and zice and mianshi):
            miss += 1
            print("partial:", name, bool(take), bool(zice), bool(mianshi))
    (SRC / "appendix_d.md").write_text("\n".join(out), encoding="utf-8")
    print("appendix_d.md written; partial:", miss)


if __name__ == "__main__":
    main()