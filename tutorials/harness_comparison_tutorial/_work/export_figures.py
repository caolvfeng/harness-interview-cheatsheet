#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 harness_atlas.html 导出 27 张静态图到 assets/fig_*.png（Chrome 无头 + 裁白边）。

用法：
    python _work/export_figures.py            # 全部
    python _work/export_figures.py 0-1 1-2    # 指定
"""
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "harness_atlas.html"
ASSETS = ROOT / "assets"
TMP = ROOT / "_work" / "_shots"
COPY = Path(tempfile.gettempdir()) / "atlas_export_copy.html"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

ALL = ["0-1", "0-2", "0-3", "0-4", "0-5",
       "1-1", "1-2", "1-3", "1-4", "1-5",
       "2-1", "2-2", "2-3", "2-4",
       "3-1", "3-2", "3-3", "3-4", "3-5",
       "4-1", "4-2", "4-3", "4-4",
       "5-1", "5-2", "5-3", "5-4"]


def parse_export(html: str):
    m = re.search(r"ATLAS_EXPORT\s*=\s*\{(.*?)\}", html, re.S)
    if not m:
        raise SystemExit("html 里找不到 ATLAS_EXPORT")
    body = m.group(1)
    d = {}
    for mm in re.finditer(r"['\"]?(\d-\d)['\"]?\s*:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]", body):
        d[mm.group(1)] = (int(mm.group(2)), int(mm.group(3)))
    return d


def shoot(fid: str, w: int, h: int):
    TMP.mkdir(parents=True, exist_ok=True)
    raw = TMP / f"raw_{fid}.png"
    if raw.exists():
        raw.unlink()
    url = "file:///" + str(COPY).replace("\\", "/") + f"?fig={fid}"
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
           "--force-device-scale-factor=1.5",
           f"--window-size={w},{h}",
           f"--screenshot={raw}", url]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    for _ in range(30):
        if raw.exists() and raw.stat().st_size > 5000:
            break
        time.sleep(0.5)
    if not raw.exists():
        raise RuntimeError(f"screenshot 失败：{fid}")
    im = Image.open(raw).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bbox = ImageChops.difference(im, bg).getbbox()
    if bbox:
        l, t, r, b = bbox
        pad = 18
        im = im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))
    out = ASSETS / f"fig_{fid}.png"
    im.save(out, optimize=True)
    return out


def main():
    html = HTML.read_text(encoding="utf-8")
    shutil.copyfile(HTML, COPY)
    exp = parse_export(html)
    ids = sys.argv[1:] or ALL
    missing = [i for i in ids if i not in exp]
    if missing:
        print("[warn] ATLAS_EXPORT 缺：", missing)
    for fid in ids:
        if fid not in exp:
            continue
        w, h = exp[fid]
        out = shoot(fid, w, h)
        print(fid, exp[fid], "->", out.name, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()