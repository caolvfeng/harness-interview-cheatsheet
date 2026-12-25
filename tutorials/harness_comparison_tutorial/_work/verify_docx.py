#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验生成的 Word 讲义：标题、表格、插图、字数、顺序。"""
import re
import sys
from docx import Document
from docx.shared import Pt

ROOT = r"D:\日常办公\harness-tutorial\harness_comparison_tutorial"
DOCX = ROOT + r"\Agent_Harness_对照教程_七样本横向对照.docx"

d = Document(DOCX)
paras = d.paragraphs
h1 = [p.text.strip() for p in paras if p.style.name == "Heading 1"]
h2 = [p.text.strip() for p in paras if p.style.name == "Heading 2"]
body = "".join(p.text for p in paras)
cn = len(re.findall(r"[\u4e00-\u9fff]", body))

print("段落数:", len(paras))
print("H1:", len(h1))
print("H2:", len(h2))
print("表格:", len(d.tables))
# 图片数
import zipfile
z = zipfile.ZipFile(DOCX)
media = [n for n in z.namelist() if n.startswith("word/media/")]
print("内嵌图片:", len(media))
print("正文汉字(段落):", cn)

print("\n--- H1 列表 ---")
for t in h1:
    print(" ", t)

# 每章表格行数
bad_tables = []
for i, t in enumerate(d.tables):
    rows = len(t.rows)
    cols = len(t.columns)
    if cols == 3 and rows == 8:  # 表头+7
        continue
    bad_tables.append((i, rows, cols))
print("\n非 8x3 表格（可能是附录表）:", bad_tables[:20])

# 章节顺序检查
order = ["第零篇"]
expect = []
print("\n--- 检查每篇是否 1 个 H1 ---")
for t in h1[:3]:
    print(" 首三个 H1:", t)