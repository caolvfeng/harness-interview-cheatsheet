# -*- coding: utf-8 -*-
"""第 3 章 DeepDoc 解析 —— ``\\n\\f\\n`` 分页、标题行/表格行/图片行/正文的 classify_line、
``[OCR]`` 与 ``?`` 行按 OCR_GLYPHS 修复与修复失败计数、双栏 reading_order。

真实锚点：internal/deepdoc（版面分析、表格结构、OCR 回退、阅读顺序）、internal/parser/parser；
commit 229eb4dc。本案例离线确定性运行：无随机、无时间、块先按阅读顺序输出。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    OCR_GLYPHS,
    Block,
    classify_line,
    parse_document,
    reading_order,
)

SAMPLE = (
    "# 第一章 成本概述\n"
    "[OCR] 铜介每上涨 10%，带动线束报价上浮，良宰假设影响评审。\n"
    "| 料号 | 单价 | 年降 |\n"
    "| 端子 | 0.32 | 3% |\n"
    "| 压接件 | 0.18 | 2% |\n"
    "[图:线束截面示意]\n"
    "正文一行：报价评审需对齐料号、税费与年降。\n"
    "\f\n"
    "# 第二章 成本预测\n"
    "碳酸裡价格回落后，电池包季度成本预测下调 8%。\n"
    "未识别行 [OCR] ???\n"
)


def main() -> None:
    print(S.section("3.1 classify_line 单行分类规则"))
    lines = ["", "# 标题行", "| 料号 | 单价 |", "[图:截面示意]", "[FIGURE 示意图]", "正文一行"]
    for line in lines:
        print(S.kv("classify", {"line": line, "type": classify_line(line)}))

    parsed = parse_document(SAMPLE)
    print(S.section("3.2 分页 / 块 / 表格归并 / OCR 计数"))
    print(S.kv("parsed", {"page_count": parsed.page_count, "blocks": len(parsed.blocks),
                          "tables": len(parsed.tables), "ocr_fixed": parsed.ocr_fixed,
                          "ocr_failed": parsed.ocr_failed}))
    print(S.kv("pages", parsed.pages))

    print(S.section("3.3 结构化块（按阅读顺序）"))
    for block in parsed.blocks:
        print(S.kv("block", {"page_no": block.page_no, "type": block.type,
                             "order": block.order, "text": block.text}))

    print(S.section("3.4 表格归并（首行为表头）"))
    for table in parsed.tables:
        print(S.kv("table", {"page_no": table.page_no, "rows": table.rows}))

    print(S.section("3.5 OCR 错别字修复表（确定性映射）"))
    glyphs = {k: OCR_GLYPHS[k] for k in sorted(OCR_GLYPHS)}
    print(S.kv("OCR_GLYPHS", glyphs))

    print(S.section("3.6 阅读顺序：单栏 vs 双栏"))
    blocks = [
        Block(type="text", text="左栏 1.1", order=1, column=0),
        Block(type="text", text="右栏 1.1", order=1, column=1),
        Block(type="text", text="左栏 1.2", order=2, column=0),
        Block(type="text", text="右栏 1.2", order=2, column=1),
    ]
    single = [b.text for b in reading_order(blocks, two_column=False)]
    double = [b.text for b in reading_order(blocks, two_column=True)]
    print(S.kv("single_column", single))
    print(S.kv("two_column", double))


if __name__ == "__main__":
    main()
