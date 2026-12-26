# -*- coding: utf-8 -*-
"""第 4 章 分块模板 —— CHUNK_METHODS 全部 8 种（naive/qa/table/laws/manual/book/paper/one）
各用一段合适小样例文本跑 chunk_document，打印首块内容/tokens/title_path 与 chunk_stats；
并对比 naive 的 chunk_token_num 与 overlap 影响；未知 method 抛 ValidationError。

真实锚点：internal/parser/splitter（窗口/标题/条款切分）、internal/parser/chunk（Chunk 结构与 metadata）；
commit 229eb4dc。本案例离线确定性运行：无随机、无时间、方法名先排序。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    CHUNK_METHODS,
    Document,
    ValidationError,
    chunk_document,
    chunk_stats,
    parse_document,
)

SAMPLES = {
    "naive": (
        "线束选型原则：铜价联动条款怎么谈，报价评审要关注哪些口径。\n"
        "年降假设对齐：良率口径统一，包装物流如何分档计费。\n"
        "材料选型权衡：轻量化收益与焊接工艺成本分别怎么算。"
    ),
    "qa": (
        "问：铜价上涨如何影响线束？\n答：每上涨 10%，线束单价上涨 4% 到 6%。\n"
        "问：铝合金的轻量化收益？\n答：冲压件比钢板件轻 30% 左右。"
    ),
    "table": (
        "| 料号 | 单价 | 年降 |\n| 端子 | 0.32 | 3% |\n| 压接件 | 0.18 | 2% |"
    ),
    "laws": "第一条 适用范围与口径。\n第二条 报价构成。\n第三条 年降与调价条款。",
    "manual": (
        "# 第一章 概述\n背景正文一行。\n## 1.1 成本结构\nBOM 占比 35%。\n"
        "## 1.2 选型原则\n材料选型权衡。"
    ),
    "book": (
        "# 第一章 概述\n背景正文一行。\n## 1.1 成本结构\nBOM 占比 35%。\n"
        "## 1.2 选型原则\n材料选型权衡。"
    ),
    "paper": (
        "# 第一章 概述\n背景正文一行。\n## 1.1 成本结构\nBOM 占比 35%。\n"
        "## 1.2 选型原则\n材料选型权衡。"
    ),
    "one": "整篇一块：BOM 成本测算中电子电器占比提升到 35%，域控制器与传感器是主要增量。",
}


def make_doc(name: str, parser_id: str) -> Document:
    return Document(id="doc-0001", kb_id="kb-0001", tenant_id="tenant-0001",
                    name=name, parser_id=parser_id)


def main() -> None:
    print(S.section("4.1 八种分块模板逐一运行"))
    rows = []
    for method in CHUNK_METHODS:
        text = SAMPLES[method]
        doc = make_doc(f"{method}.txt", method)
        parsed = parse_document(text)
        chunks = chunk_document(doc, parsed, method=method)
        first = S.chunk_brief(chunks[0]) if chunks else None
        rows.append({"method": method, "stats": chunk_stats(chunks), "first_chunk": first})
    for row in rows:
        print(S.kv("template", row))

    print(S.section("4.2 naive 模板：chunk_token_num 与 overlap 对块数的影响"))
    naive_text = SAMPLES["naive"]
    doc = make_doc("naive.txt", "naive")
    parsed = parse_document(naive_text)
    effect = []
    for token_num, overlap in ((100, 16), (8, 0), (8, 4)):
        chunks = chunk_document(doc, parsed, chunk_token_num=token_num, overlap=overlap)
        effect.append({"chunk_token_num": token_num, "overlap": overlap,
                       "stats": chunk_stats(chunks),
                       "second_chunk": S.chunk_brief(chunks[1]) if len(chunks) > 1 else None})
    for row in effect:
        print(S.kv("naive_window", row))

    print(S.section("4.3 未知分块模板抛 ValidationError"))
    try:
        chunk_document(doc, parsed, method="general")
        print(S.kv("unknown_method", {"raised": False}))
    except ValidationError as exc:
        print(S.kv("unknown_method", {"raised": True, "error_type": "ValidationError",
                                      "message": str(exc)}))


if __name__ == "__main__":
    main()
