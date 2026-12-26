#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_01_converters_document.py —— 第 1 章 数据基元：Converter 与 Document

对应章节：第 1 章（Document / 转换器）
真实源码：haystack/dataclasses/document.py、haystack/components/converters/txt.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_01_converters_document.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, fresh_dir, real_available  # noqa: E402

from mini_haystack import Document, TextFileToDocument, replace_document  # noqa: E402


def main() -> None:
    work = fresh_dir("demo_01")
    f1 = work / "线束报价.txt"
    f1.write_text("线束报价需拆分铜价、胶料、端子与人工四项。", encoding="utf-8-sig")
    f2 = work / "bom说明.txt"
    f2.write_text("BOM 成本测算包含材料费、工序费与物流费三部分。", encoding="utf-8")

    section("1. TextFileToDocument：默认 store_full_path=False 只存 basename")
    conv = TextFileToDocument(encoding="utf-8-sig")
    out = conv.run(sources=[f1, f2], meta={"batch": "2026Q4", "cat": "线束"})
    docs = out["documents"]
    kv("documents 数", len(docs))
    kv("doc0 meta", docs[0].meta)
    kv("doc0 content", docs[0].content)
    kv("doc0 id", docs[0].id)

    section("2. store_full_path=True 时 meta['file_path'] 是完整路径（归一化后为 <WORK> 下）")
    out2 = TextFileToDocument(store_full_path=True).run(sources=[f1])
    kv("file_path", out2["documents"][0].meta["file_path"])

    section("3. Document 的字段与 id 算法（sha256）")
    kv("字段", ["id", "content", "blob", "meta", "score", "embedding", "sparse_embedding", "multivector_embedding"])
    kv("to_dict(flatten=True) 的键", sorted(docs[0].to_dict().keys()))
    d_meta = Document(content="铜价联动", meta={"cat": "线束", "score": 999})
    kv("meta 里与字段同名（score）的键在 flatten=True 时留在嵌套 meta 里", d_meta.to_dict()["meta"])
    d2 = Document.from_dict(docs[0].to_dict())
    kv("to_dict → from_dict 往返相等", d2 == docs[0] and d2.id == docs[0].id)
    d3 = replace_document(docs[0], content="改写后的内容")
    kv("replace 改 content 后 id 保持不变（dataclasses.replace 语义）", d3.id == docs[0].id)
    d4 = Document(content="改写后的内容", meta=docs[0].meta)
    kv("用同内容重新构造 id 不同（因为 meta 不同 / id 由全部字段哈希）", d4.id != docs[0].id)

    section("4. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.converters.txt import TextFileToDocument as RTxt

        rout = RTxt(encoding="utf-8-sig").run(sources=[f1, f2], meta={"batch": "2026Q4", "cat": "线束"})
        rd = rout["documents"]
        kv("真实侧 doc0 id", rd[0].id)
        kv("mini 侧 doc0 id", docs[0].id)
        kv("真实侧与 mini 侧 meta 一致", rd[0].meta == docs[0].meta)
        kv("断言：两侧 id 逐字符一致", rd[0].id == docs[0].id)
        kv("断言：两侧 to_dict(flatten=True) 一致", rd[0].to_dict() == docs[0].to_dict())
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("5. 小结")
    kv("断言：documents 数为 2", len(docs) == 2)
    kv("断言：默认 meta.file_path 是 basename", docs[0].meta["file_path"] == "线束报价.txt")
    kv("断言：batch meta 被合并进去", docs[0].meta["batch"] == "2026Q4" and docs[1].meta["batch"] == "2026Q4")


if __name__ == "__main__":
    main()