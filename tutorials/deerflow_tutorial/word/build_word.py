#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 word/content/*.md 组装成 DeerFlow 教程 Word 讲义。

用法（在 deerflow_tutorial 目录下）：
    python word/build_word.py

内容标记：
    # / ## / ###   → Heading 1/2/3（每个“篇”另起一页）
    ```...```      → 代码块
    | a | b |      → 表格（首行表头）
    {{include:path}}              → 嵌入工程内真实文件（相对 deerflow_tutorial）
    {{include:path#L10-L40}}      → 只嵌入第 10–40 行（闭区间）
    {{include:real:path#L10-L40}} → 嵌入真实 DeerFlow harness 源码（packages/harness/deerflow）
    {{include:app:path#L10-L40}}  → 嵌入真实 DeerFlow app 源码（backend/app）
    其余非空行     → 正文段落；支持 `inline code` 与 **bold**
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
PROJECT = ROOT.parent
REAL_BACKEND = Path(os.environ.get("DEERFLOW_SRC_ROOT", r"D:\日常办公\harness-tutorial\_refs\deer-flow\backend"))
REAL_HARNESS = REAL_BACKEND / "packages" / "harness" / "deerflow"
OUT = PROJECT / "DeerFlow_工程化教程_基于真实deer-flow与mini_deerflow源码.docx"

FONT_CN_BODY = "宋体"
FONT_CN_HEAD = "黑体"
FONT_EN = "Times New Roman"
FONT_MONO = "Consolas"

PPR_AFTER_SHD = (
    "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
    "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd",
    "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
    "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
    "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr",
    "w:sectPr", "w:pPrChange",
)
TCPR_AFTER_SHD = (
    "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign",
    "w:hideMark", "w:headers", "w:cellIns", "w:cellDel", "w:cellMerge", "w:tcPrChange",
)
SECTPR_AFTER_PGNUM = (
    "w:cols", "w:formProt", "w:vAlign", "w:noEndnote", "w:titlePg", "w:textDirection",
    "w:bidi", "w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange",
)


def set_run_font(run, ascii_font, east_font, size, bold=False, color=(0, 0, 0)):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), ascii_font)
    rfonts.set(qn("w:hAnsi"), ascii_font)
    rfonts.set(qn("w:eastAsia"), east_font)
    rfonts.set(qn("w:cs"), ascii_font)


def set_style_font(style, ascii_font, east_font, size, bold=False):
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    rfonts.set(qn("w:ascii"), ascii_font)
    rfonts.set(qn("w:hAnsi"), ascii_font)
    rfonts.set(qn("w:eastAsia"), east_font)
    rfonts.set(qn("w:cs"), ascii_font)


def add_paragraph_shading(paragraph_or_style_element, fill):
    ppr = paragraph_or_style_element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.insert_element_before(shd, *PPR_AFTER_SHD)


def setup_document() -> Document:
    doc = Document()
    normal = doc.styles["Normal"]
    set_style_font(normal, FONT_EN, FONT_CN_BODY, 12)
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(4)
    pf.first_line_indent = Pt(24)

    h1 = doc.styles["Heading 1"]
    set_style_font(h1, FONT_EN, FONT_CN_HEAD, 14, bold=True)
    h1.paragraph_format.space_before = Pt(10)
    h1.paragraph_format.space_after = Pt(5)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.first_line_indent = Pt(0)
    h1.paragraph_format.line_spacing = 1.3
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    h2 = doc.styles["Heading 2"]
    set_style_font(h2, FONT_EN, FONT_CN_HEAD, 12, bold=True)
    h2.paragraph_format.space_before = Pt(8)
    h2.paragraph_format.space_after = Pt(4)
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.first_line_indent = Pt(0)
    h2.paragraph_format.line_spacing = 1.3
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    h3 = doc.styles["Heading 3"]
    set_style_font(h3, FONT_EN, FONT_CN_HEAD, 11, bold=True)
    h3.paragraph_format.space_before = Pt(6)
    h3.paragraph_format.space_after = Pt(3)
    h3.paragraph_format.keep_with_next = True
    h3.paragraph_format.first_line_indent = Pt(0)
    h3.paragraph_format.line_spacing = 1.3
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    code = doc.styles.add_style("Code Block", WD_STYLE_TYPE.PARAGRAPH)
    code.base_style = normal
    set_style_font(code, FONT_MONO, FONT_CN_BODY, 8.5)
    cpf = code.paragraph_format
    cpf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    cpf.line_spacing = 1.0
    cpf.space_before = Pt(3)
    cpf.space_after = Pt(6)
    cpf.first_line_indent = Pt(0)
    cpf.left_indent = Cm(0.3)
    cpf.right_indent = Cm(0.3)
    cpf.keep_together = True
    add_paragraph_shading(code.element, "F2F2F2")

    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(section, side, Cm(2.5))

    settings = doc.settings.element
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    settings.append(update_fields)
    return doc


def add_cover(doc: Document) -> None:
    def centered(text, size, bold, space_before, east=FONT_CN_HEAD):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.2
        run = p.add_run(text)
        set_run_font(run, FONT_EN, east, size, bold=bold)

    centered("DeerFlow 工程化教程", 18, True, 170)
    centered("Super-Agent Harness 机制剖析：装配、状态、沙箱、MCP、子代理、流与网关", 11, False, 12)
    centered("基于 bytedance/deer-flow@8466bb9（backend 2.3.0-dev）真实源码 + 纯 Python mini_deerflow", 10.5, False, 12, east=FONT_CN_BODY)
    centered("面向 Agent 算法工程师 / Agent 产品经理求职与个人能力成长", 10.5, False, 160, east=FONT_CN_BODY)
    centered("配套源码：deerflow_tutorial/（32 个离线 demo · 32 份快照 · 13 个测试文件 · mini_deerflow）", 10.5, False, 18, east=FONT_CN_BODY)
    centered("2026 年 12 月", 10.5, False, 12, east=FONT_CN_BODY)


def add_page_number_footer(section) -> None:
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run()
    set_run_font(run, FONT_EN, FONT_CN_BODY, 9)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)

    sect_pr = section._sectPr
    pg_num = OxmlElement("w:pgNumType")
    pg_num.set(qn("w:start"), "1")
    sect_pr.insert_element_before(pg_num, *SECTPR_AFTER_PGNUM)


def add_toc_page(doc: Document) -> None:
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.first_line_indent = Pt(0)
    title.paragraph_format.space_before = Pt(6)
    title.paragraph_format.space_after = Pt(10)
    run = title.add_run("目　录")
    set_run_font(run, FONT_EN, FONT_CN_HEAD, 14, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing = 1.2
    field_run = p.add_run()
    set_run_font(field_run, FONT_EN, FONT_CN_BODY, 12)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "打开文档时若提示更新域请选择“是”；或右键此处选择“更新域”，即可生成带页码的目录。"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, sep, placeholder, end):
        field_run._r.append(node)


def add_code_block(doc: Document, lines: list[str]) -> None:
    p = doc.add_paragraph(style="Code Block")
    p.paragraph_format.keep_together = len(lines) <= 45
    run = p.add_run("\n".join(lines))
    set_run_font(run, FONT_MONO, FONT_CN_BODY, 8.5)


def shade_cell(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.insert_element_before(shd, *TCPR_AFTER_SHD)


def add_table(doc: Document, rows: list[list[str]]) -> None:
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    def display_len(text: str) -> int:
        return sum(2 if ord(ch) > 127 else 1 for ch in text)

    weights = [max(display_len(r[i]) for r in rows) for i in range(ncols)]
    weights = [min(max(w, 8), 46) for w in weights]
    total = sum(weights)
    widths = [Cm(16.0 * w / total) for w in weights]
    for ri, row in enumerate(rows):
        tr = table.rows[ri]
        tr_pr = tr._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        if ri == 0:
            tr_pr.append(OxmlElement("w:tblHeader"))
        for ci, value in enumerate(row):
            cell = tr.cells[ci]
            cell.width = widths[ci]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            pf = p.paragraph_format
            pf.first_line_indent = Pt(0)
            pf.left_indent = Pt(0)
            pf.right_indent = Pt(0)
            pf.line_spacing = 1.0
            pf.space_before = Pt(1)
            pf.space_after = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (ri == 0 or ci == 0) else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(value)
            set_run_font(run, FONT_EN, FONT_CN_BODY, 10.5, bold=(ri == 0))
            if ri == 0:
                shade_cell(cell, "D9D9D9")


INCLUDE = re.compile(r"^\{\{include:([^}#]+?)(?:#L(\d+)-L(\d+))?\}\}$")


def expand_include(spec_line: str) -> list[str]:
    match = INCLUDE.match(spec_line.strip())
    if not match:
        raise ValueError(f"无法识别的 include 指令：{spec_line}")
    rel_path, start, end = match.group(1).strip(), match.group(2), match.group(3)
    if rel_path.startswith("real:"):
        sub = rel_path[len("real:"):]
        file_path = (REAL_HARNESS / sub).resolve()
        display_path = f"backend/packages/harness/deerflow/{sub}"
    elif rel_path.startswith("app:"):
        sub = rel_path[len("app:"):]
        file_path = (REAL_BACKEND / "app" / sub).resolve()
        display_path = f"backend/app/{sub}"
    else:
        file_path = (PROJECT / rel_path).resolve()
        display_path = rel_path
    if not file_path.is_file():
        raise FileNotFoundError(f"include 指向的文件不存在：{file_path}")
    all_lines = file_path.read_text(encoding="utf-8").splitlines()
    total = len(all_lines)
    if start and end:
        begin, finish = int(start), int(end)
        if begin < 1 or finish > total or begin > finish:
            raise ValueError(f"include 行号越界：{rel_path}#L{begin}-L{finish}（共 {total} 行）")
        chosen = all_lines[begin - 1:finish]
        header = f"# ── {display_path}（第 {begin}–{finish} 行，文件共 {total} 行）"
    else:
        chosen = all_lines
        header = f"# ── {display_path}（全文 {total} 行）"
    return [header] + [line.rstrip() for line in chosen]


def add_body_paragraph(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="Normal")
    for part in re.split(r"(\*\*.*?\*\*|`[^`]+`)", text):
        if not part:
            continue
        if len(part) > 4 and part.startswith("**") and part.endswith("**"):
            run = p.add_run(part[2:-2])
            run.bold = True
            set_run_font(run, FONT_EN, FONT_CN_BODY, 12)
        elif len(part) > 2 and part.startswith("`") and part.endswith("`"):
            run = p.add_run(part[1:-1])
            set_run_font(run, FONT_MONO, FONT_CN_BODY, 10.5)
        else:
            run = p.add_run(part)
            set_run_font(run, FONT_EN, FONT_CN_BODY, 12)


def render_markdown(doc: Document, text: str, state: dict) -> None:
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("{{include:"):
            add_code_block(doc, expand_include(line))
            i += 1
            continue
        if line.startswith("```"):
            block: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i].rstrip())
                i += 1
            add_code_block(doc, block)
            i += 1
            continue
        if line.startswith("|"):
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            add_table(doc, rows)
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith("# "):
            heading = doc.add_heading(line[2:].strip(), level=1)
            if state["h1_seen"]:
                heading.paragraph_format.page_break_before = True
            state["h1_seen"] = True
        elif line.strip():
            add_body_paragraph(doc, line.strip())
        i += 1


def main() -> None:
    doc = setup_document()
    add_cover(doc)

    toc_section = doc.add_section(WD_SECTION.NEW_PAGE)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(toc_section, side, Cm(2.5))
    add_toc_page(doc)

    body = doc.add_section(WD_SECTION.NEW_PAGE)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(body, side, Cm(2.5))
    add_page_number_footer(body)

    state = {"h1_seen": False}
    files = sorted(CONTENT.glob("*.md"))
    if not files:
        raise SystemExit(f"没有找到内容文件：{CONTENT}/*.md")
    for path in files:
        render_markdown(doc, path.read_text(encoding="utf-8"), state)

    doc.save(OUT)
    print(f"已生成：{OUT}（内容文件 {len(files)} 个）")


if __name__ == "__main__":
    main()