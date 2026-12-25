# -*- coding: utf-8 -*-
"""Generate placeholder PNGs for figures that will be exported later by the atlas build."""
import os, struct, zlib

ROOT = r"D:\日常办公\harness-tutorial\harness_comparison_tutorial"
ASSETS = os.path.join(ROOT, "assets")
os.makedirs(ASSETS, exist_ok=True)

FIGS = ["0-1", "0-2", "0-3", "0-4", "0-5"]


def png(width, height, rgb=(245, 247, 250)):
    raw = b""
    row = b"\x00" + bytes(rgb) * width
    for _ in range(height):
        raw += row
    comp = zlib.compress(raw, 9)

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", comp) + chunk(b"IEND", b""))


for name in FIGS:
    p = os.path.join(ASSETS, f"fig_{name}.png")
    with open(p, "wb") as f:
        f.write(png(1120, 720))
    print("wrote", p)
