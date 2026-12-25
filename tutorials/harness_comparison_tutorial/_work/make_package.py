#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包交付 zip：docx + 图册 + source + assets + docs + debate + README + 对账底稿与脚本。"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Agent_Harness_对照教程_交付包.zip"

items = [
    ("Agent_Harness_对照教程_七样本横向对照.docx", ROOT / "Agent_Harness_对照教程_七样本横向对照.docx"),
    ("harness_atlas.html", ROOT / "harness_atlas.html"),
    ("README.md", ROOT / "README.md"),
]


def add_dir(prefix: str, folder: Path, patterns):
    if not folder.exists():
        return
    for pat in patterns:
        for f in sorted(folder.glob(pat)):
            if f.is_file():
                items.append((f"{prefix}/{f.name}", f))


add_dir("source", ROOT / "source", ["*.md"])
add_dir("assets", ROOT / "assets", ["*.png"])
add_dir("docs", ROOT / "docs", ["*.md"])
add_dir("debate", ROOT / "debate", ["*.md"])
add_dir("_work/facts", ROOT / "_work" / "facts", ["*.md"])
add_dir("_work/facts/pack", ROOT / "_work" / "facts" / "pack", ["*.md"])
add_dir("_work", ROOT / "_work", ["*.py", "*.ps1"])

if OUT.exists():
    OUT.unlink()
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for arc, src in items:
        z.write(src, arc)

print("wrote", OUT.name, f"{OUT.stat().st_size/1024/1024:.2f} MB", "files", len(items))
# 完整性自检
with zipfile.ZipFile(OUT) as z:
    bad = z.testzip()
    names = z.namelist()
print("testzip:", bad, "entries:", len(names))
print("has docx:", any(n.endswith(".docx") for n in names),
      "has atlas:", "harness_atlas.html" in names,
      "png:", sum(1 for n in names if n.endswith(".png")),
      "md source:", sum(1 for n in names if n.startswith("source/")),
      "debate:", sum(1 for n in names if n.startswith("debate/") and n.endswith(".md")))