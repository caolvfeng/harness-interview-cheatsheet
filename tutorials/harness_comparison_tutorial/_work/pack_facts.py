#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 7 份事实卡按节号横向拼成 pack_NN.md（每节：7 个样本同节并排）。"""
import re
from pathlib import Path

FACTS = Path(r"D:\日常办公\harness-tutorial\harness_comparison_tutorial\_work\facts")
OUT = FACTS / "pack"
OUT.mkdir(exist_ok=True)

KEYS = [("pi", "PI Agent"), ("da", "DeepAgents"), ("dsh", "DSH / Cordis"),
        ("oc", "OpenCode"), ("df", "DeerFlow"), ("codex", "Codex CLI"), ("hermes", "Hermes Agent")]


def split_sections(text):
    lines = text.splitlines()
    sec = {}
    cur = None
    buf = []
    for ln in lines:
        m = re.match(r"^##\s+(\d+)\.", ln)
        if m:
            if cur is not None:
                sec[cur] = "\n".join(buf).strip()
            cur = int(m.group(1))
            buf = [ln]
        elif cur is not None:
            buf.append(ln)
    if cur is not None:
        sec[cur] = "\n".join(buf).strip()
    return sec


allsec = {}
for k, name in KEYS:
    p = FACTS / f"{k}.md"
    t = p.read_text(encoding="utf-8")
    allsec[k] = split_sections(t)
    print(k, "sections:", sorted(allsec[k].keys()) == list(range(24)), len(t))

for n in range(24):
    parts = []
    for k, name in KEYS:
        body = allsec[k].get(n, "（缺）")
        parts.append(f"\n\n<!-- ===== {name} ===== -->\n{body}\n")
    out = OUT / f"pack_{n:02d}.md"
    out.write_text(f"# 第 {n} 节 · 七样本横向素材\n" + "".join(parts), encoding="utf-8")
    print(out.name, sum(len(allsec[k].get(n, '')) for k, _ in KEYS))