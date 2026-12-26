# -*- coding: utf-8 -*-
"""mini_ragflow.deepdoc —— 版面分类 / 表格归并 / OCR 回退 / 阅读顺序。

真实侧 DeepDoc 在 `internal/deepdoc`（版面分析、表格结构、OCR、阅读顺序）与
`internal/parser/parser` 各文件解析器；mini 用确定性规则复刻同样的块类型与回退语义。
"""
from dataclasses import dataclass

OCR_GLYPHS: dict[str, str] = {
    "铜介": "铜价",
    "线柬": "线束",
    "良宰": "良率",
    "铝台金": "铝合金",
    "碳酸裡": "碳酸锂",
}


@dataclass
class Block:
    """版面块。真实侧对应 `internal/deepdoc` 的版面元素（含 bbox 坐标）。"""

    type: str
    text: str
    page_no: int = 0
    bbox: tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0)
    order: int = 0
    column: int = 0


@dataclass
class Table:
    """表格块：rows 为单元格二维表，首行是表头。"""

    page_no: int
    rows: list[list[str]]
    caption: str = ""


@dataclass
class ParsedDoc:
    """解析产物：pages 为各页原始文本，tables/blocks 为结构化块。"""

    pages: list[str]
    tables: list[Table]
    blocks: list[Block]
    ocr_fixed: int = 0
    ocr_failed: int = 0
    page_count: int = 0


def classify_line(line: str) -> str:
    """单行分类：title / table / figure / text / blank。"""
    stripped = line.strip()
    if not stripped:
        return "blank"
    if stripped.startswith("#"):
        return "title"
    if stripped.startswith("|") and stripped.endswith("|"):
        return "table"
    if stripped.startswith("[图") or stripped.startswith("[FIGURE"):
        return "figure"
    return "text"


def _repair_line(line: str, glyphs: dict[str, str]) -> tuple[str, int]:
    """按 OCR 错别字表修复；返回 (修复后文本, 修复命中次数)。"""
    fixed = 0
    repaired = line
    for wrong, right in glyphs.items():
        if wrong in repaired:
            repaired = repaired.replace(wrong, right)
            fixed += 1
    return repaired, fixed


def _split_row(row: str) -> list[str]:
    cells = [c.strip() for c in row.strip().strip("|").split("|")]
    return cells


def parse_document(text: str, ocr: bool = True) -> ParsedDoc:
    """把纯文本按页分隔符 ``\\f`` 切分，归并表格并完成 OCR 回退。"""
    raw_pages = text.split("\f")
    pages: list[str] = []
    tables: list[Table] = []
    blocks: list[Block] = []
    ocr_fixed = 0
    ocr_failed = 0
    order = 0

    for page_idx, raw_page in enumerate(raw_pages, start=1):
        pages.append(raw_page)
        lines = raw_page.split("\n")
        pending_table: list[str] = []

        def flush_table() -> None:
            nonlocal pending_table
            if pending_table:
                rows = [_split_row(r) for r in pending_table]
                tables.append(Table(page_no=page_idx, rows=rows))
                pending_table = []

        for raw_line in lines:
            line = raw_line.rstrip()
            if ocr and ("?" in line or "[OCR]" in line):
                repaired, fixed = _repair_line(line, OCR_GLYPHS)
                ocr_fixed += fixed
                still_bad = ("?" in repaired or "[OCR]" in repaired)
                if still_bad:
                    ocr_failed += 1
                else:
                    line = repaired
            kind = classify_line(line)
            if kind == "table":
                pending_table.append(line)
                continue
            flush_table()
            if kind == "blank":
                continue
            blocks.append(Block(type=kind, text=line, page_no=page_idx, order=order))
            order += 1
        flush_table()

    return ParsedDoc(
        pages=pages,
        tables=tables,
        blocks=blocks,
        ocr_fixed=ocr_fixed,
        ocr_failed=ocr_failed,
        page_count=len(raw_pages),
    )


def reading_order(blocks: list[Block], two_column: bool = False) -> list[Block]:
    """按阅读顺序排序；双栏时先左栏（column 0）后右栏（column 1）。"""
    if two_column:
        return sorted(blocks, key=lambda b: (b.column, b.order))
    return sorted(blocks, key=lambda b: b.order)
