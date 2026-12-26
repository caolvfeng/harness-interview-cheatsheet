#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_02_clean_split.py —— 第 2 章 清洗与分块：DocumentCleaner + DocumentSplitter

对应章节：第 2 章（预处理）
真实源码：haystack/components/preprocessors/document_cleaner.py、document_splitter.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_02_clean_split.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import Document, DocumentCleaner, DocumentSplitter  # noqa: E402

RAW = "  线束 报价\t\t明细\n\n\n第一行  铜价联动\n  第二行  端子压接  \n\n第三行 报价评审  "
LONG = "线束选型 需核对 端子 与 护套 的匹配 端子压接高度 是 关键 参数 铜价 波动 影响 线束 报价 评审 年降 条款 也要 对齐 "


def main() -> None:
    section("1. DocumentCleaner：默认去多余空白 + 去空行")
    docs = [Document(content=RAW, meta={"src": "raw"}), Document(content="   ", meta={"src": "blank"})]
    cleaned = DocumentCleaner().run(documents=docs)["documents"]
    kv("清洗后条数", len(cleaned))
    kv("清洗后 content", repr(cleaned[0].content))
    kv("keep_id=False 时 id 重新按内容算", cleaned[0].id != docs[0].id)
    c2 = DocumentCleaner(keep_id=True, strip_whitespaces=True, remove_substrings=["铜价联动"]).run(documents=[docs[0]])["documents"]
    kv("strip + remove_substrings 结果", repr(c2[0].content))
    kv("keep_id=True 保原 id", c2[0].id == docs[0].id)
    c3 = DocumentCleaner(min_content_length=5).run(documents=[Document(content="短"), Document(content="足够长的一段文本")])["documents"]
    kv("min_content_length=5 丢弃短文档后条数", len(c3))
    try:
        DocumentSplitter(split_length=4, split_overlap=4)
    except ValueError as e:
        kv("split_overlap >= split_length 的报错", str(e))

    section("2. DocumentSplitter：split_by=word，split_length=8，split_overlap=2")
    d = Document(content=LONG.rstrip(), meta={"src": "long"})
    sp = DocumentSplitter(split_by="word", split_length=8, split_overlap=2)
    splits = sp.run(documents=[d])["documents"]
    kv("分块数", len(splits))
    for i, s in enumerate(splits):
        kv(f"split[{i}]", f"len={len(s.content)} start={s.meta['split_idx_start']} text={s.content!r}")
    kv("split[0] meta 键", sorted(splits[0].meta.keys()))
    kv("split[1] _split_overlap", splits[1].meta.get("_split_overlap"))
    kv("每块 source_id 都等于原 doc.id", all(s.meta["source_id"] == d.id for s in splits))

    section("3. split_by=passage：连续两个换行作为段落边界，分隔符保留在前一段")
    pd = Document(content="第一段 铜价联动\n\n第二段 端子压接\n\n第三段 年降条款")
    ps = DocumentSplitter(split_by="passage", split_length=2).run(documents=[pd])["documents"]
    kv("passage 分块", [s.content for s in ps])
    try:
        DocumentSplitter(split_by="token")
    except ValueError as e:
        kv("mini 不支持 token 分块的报错", str(e))

    section("4. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.preprocessors import DocumentCleaner as RCleaner, DocumentSplitter as RSplitter

        rcl = RCleaner().run(documents=[RDocument(content=RAW, meta={"src": "raw"}), RDocument(content="   ", meta={"src": "blank"})])["documents"]
        kv("真实清洗后条数 / 文本", (len(rcl), rcl[0].content))
        kv("断言：清洗文本一致", rcl[0].content == cleaned[0].content)
        rs = RSplitter(split_by="word", split_length=8, split_overlap=2).run(documents=[RDocument(content=LONG.rstrip(), meta={"src": "long"})])["documents"]
        kv("真实分块数 / mini 分块数", (len(rs), len(splits)))
        kv("断言：每块 content 与 id 一致", [x.content for x in rs] == [x.content for x in splits] and [x.id for x in rs] == [x.id for x in splits])
        kv("断言：_split_overlap 一致", [x.meta.get("_split_overlap") for x in rs] == [x.meta.get("_split_overlap") for x in splits])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("5. 小结")
    kv("断言：默认清洗把连续空白压成一个空格", cleaned[0].content.startswith("线束 报价 明细"))
    kv("断言：分块数 ≥ 2 且有重叠", len(splits) >= 2 and bool(splits[1].meta.get("_split_overlap")))
    kv("断言：split_idx_start 单调递增", [s.meta["split_idx_start"] for s in splits] == sorted(s.meta["split_idx_start"] for s in splits))


if __name__ == "__main__":
    main()