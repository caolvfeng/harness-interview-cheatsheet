#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 pack_01..20 各取每个样本的前 1–2 条要点，生成 matrix_digest.md（给 0.4 与 5.3 用）。"""
import re
from pathlib import Path

PACK = Path(r"D:\日常办公\harness-tutorial\harness_comparison_tutorial\_work\facts\pack")
OUT = PACK.parent / "matrix_digest.md"
KEYS = [("PI Agent", "pi"), ("DeepAgents", "da"), ("DSH / Cordis", "dsh"), ("OpenCode", "oc"),
        ("DeerFlow", "df"), ("Codex CLI", "codex"), ("Hermes Agent", "hermes")]


def block_for(text, name):
    # find "<!-- ===== name =====" then until next "<!-- ===== "
    m = re.search(r"<!-- ===== " + re.escape(name) + r" ===== -->\n(.*?)(?=\n<!-- ===== |\Z)", text, re.S)
    return m.group(1).strip() if m else ""


def clean(s):
    s = re.sub(r"\*\*", "", s)
    s = re.sub(r"`", "", s)
    s = re.sub(r"（[^）]*(?:章|节|第)[^）]*）$", "", s)
    return s.strip()


def digest(block, limit=190):
    lines = [l.rstrip() for l in block.splitlines()]
    out = []
    for ln in lines:
        t = ln.strip()
        if not t or t.startswith("#"):
            continue
        if t.startswith("- ") or t.startswith("* ") or t[:3].strip().rstrip(".").isdigit():
            out.append(clean(t.lstrip("-* ").strip()))
        if len(out) >= 2:
            break
    if not out:
        out = [clean(ln)[:limit] for ln in lines if ln.strip()][:1]
    res = "；".join(out)
    res = re.sub(r"\s+", " ", res)
    return res[:limit]


parts = ["# 七样本 × 二十组成 速览摘要（matrix_digest）\n"]
for n in range(1, 21):
    t = (PACK / f"pack_{n:02d}.md").read_text(encoding="utf-8")
    head = t.splitlines()[0]
    parts.append(f"\n## pack_{n:02d} · {head}\n")
    for name, k in KEYS:
        b = block_for(t, name)
        parts.append(f"- **{name}**：{digest(b)}")
OUT.write_text("\n".join(parts), encoding="utf-8")
print("written", OUT, len(OUT.read_text(encoding='utf-8')))