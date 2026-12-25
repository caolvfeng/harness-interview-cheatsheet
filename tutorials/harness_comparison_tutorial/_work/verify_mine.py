# -*- coding: utf-8 -*-
import pathlib, re
ROOT = pathlib.Path(r"D:\日常办公\harness-tutorial\harness_comparison_tutorial")
files = ["00_front.md", "ch00_1.md", "ch00_2.md", "ch00_3.md", "ch00_4.md", "ch00_5.md"]
ORDER = ["PI", "DeepAgents", "DSH", "OpenCode", "DeerFlow", "Codex CLI", "Hermes"]
for name in files:
    p = ROOT / "source" / name
    t = p.read_text(encoding="utf-8")
    lines = t.splitlines()
    body = "\n".join(l for l in lines if not l.startswith(("|", "!", "#")))
    n = sum(1 for ch in body if "\u4e00" <= ch <= "\u9fff")
    print("=" * 60)
    print(name, "汉字=", n)
    print("H1:", lines[0])
    if name.startswith("ch"):
        for sec in ["## 1. 一句人话", "## 2. 生活类比", "## 3. 一张图", "## 4. 七样本对照",
                    "## 5. 共性与代价", "## 6. 反例", "## 7. 一句话带走"]:
            print("  节", "OK" if sec in t else "MISSING " + sec)
        rows = [l for l in lines if l.startswith("|")][2:]
        print("  表行=", len(rows))
        for i, r in enumerate(rows):
            first = r.strip().strip("|").split("|")[0].strip()
            ok = ORDER[i] in first
            print("   ", i + 1, first, "OK" if ok else "MISMATCH")
        print("  出处:", "OK" if "本章事实出处" in t else "MISSING")
        print("  代码块:", "有" if "```" in t else "无")
        emoji = [ch for ch in t if ord(ch) > 0x1F000]
        print("  emoji:", emoji if emoji else "无")
