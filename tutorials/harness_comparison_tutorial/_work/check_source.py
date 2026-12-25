#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check the 27 chapter markdown sources against STYLE_GUIDE hard rules."""
import re, sys, os
from pathlib import Path

ROOT = Path(r"D:\日常办公\harness-tutorial\harness_comparison_tutorial")
SRC = ROOT / "source"
ORDER = ["PI", "DeepAgents", "DSH", "OpenCode", "DeerFlow", "Codex CLI", "Hermes"]
SECTIONS = ["## 1. 一句人话", "## 2. 生活类比", "## 3. 一张图", "## 4. 七样本对照",
            "## 5. 共性与代价", "## 6. 反例", "## 7. 一句话带走"]


def cn_count(s):
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")


def check(path: Path):
    t = path.read_text(encoding="utf-8")
    issues = []
    lines = t.splitlines()
    if not lines or not lines[0].startswith("# "):
        issues.append("缺 H1")
    for sec in SECTIONS:
        if sec not in t:
            issues.append("缺节:" + sec)
    # tables
    tables = []
    cur = []
    for ln in lines:
        if ln.startswith("|"):
            cur.append(ln)
        else:
            if cur:
                tables.append(cur); cur = []
    if cur: tables.append(cur)
    sample_tbl = None
    for tb in tables:
        head = [c.strip() for c in tb[0].strip().strip("|").split("|")]
        if head and head[0].startswith("样本"):
            sample_tbl = tb
            break
    rows = 0
    if sample_tbl is None:
        issues.append("没找到样本对照表")
    else:
        data = [r for r in sample_tbl[2:]]
        rows = len(data)
        if rows != 7:
            issues.append(f"对照表行数={rows}!=7")
        for idx, r in enumerate(data[:7]):
            first = r.strip().strip("|").split("|")[0].strip()
            if ORDER[idx] not in first:
                issues.append(f"第{idx+1}行样本名'{first}'预期{ORDER[idx]}")
    # count chars excluding tables, image lines, headings
    body_lines = [ln for ln in lines if not ln.startswith("|") and not ln.startswith("![") and not ln.startswith("#")]
    body = "\n".join(body_lines)
    n = cn_count(body)
    if n < 2800:
        issues.append(f"汉字数偏少:{n}")
    if n > 5600:
        issues.append(f"汉字数偏多:{n}")
    imgs = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", t)
    for alt, p in imgs:
        ap = (SRC / p).resolve()
        if not ap.exists():
            issues.append("图不存在:" + str(ap.name))
    if not imgs:
        issues.append("无图片引用")
    if "> 本章事实出处" not in t and "出处" not in t:
        issues.append("缺出处行")
    if "```" in t:
        issues.append("含代码块")
    return n, rows, issues


def main():
    files = sorted(SRC.glob("ch*.md"))
    total = 0
    bad = 0
    for f in files:
        n, rows, issues = check(f)
        total += n
        flag = "OK " if not issues else "!! "
        if issues: bad += 1
        print(f"{flag}{f.name:14s} 汉字={n:5d} 表行={rows} {'; '.join(issues)}")
    print(f"files={len(files)} total_cn={total} bad={bad}")
    app = sorted(SRC.glob("appendix_*.md"))
    for f in app:
        t = f.read_text(encoding="utf-8")
        print("APP", f.name, "汉字=", cn_count(t))


if __name__ == "__main__":
    main()