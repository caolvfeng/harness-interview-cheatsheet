# -*- coding: utf-8 -*-
import pathlib, sys
ROOT = pathlib.Path(r"D:\日常办公\harness-tutorial\harness_comparison_tutorial")
files = ["00_front.md", "ch00_1.md", "ch00_2.md", "ch00_3.md", "ch00_4.md", "ch00_5.md"]
for name in files:
    p = ROOT / "source" / name
    t = p.read_text(encoding="utf-8")
    body = "\n".join(l for l in t.splitlines() if not l.startswith(("|", "!", "#")))
    n = sum(1 for ch in body if "\u4e00" <= ch <= "\u9fff")
    print(name, n)
