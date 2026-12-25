#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《Agent Harness 对照教程》Word 构建脚本。

用法：
    python _work/build_word.py

输入：
    source/00_front.md, source/ch00_1.md ... ch05_4.md, source/appendix_a.md ... appendix_d.md
    assets/fig_*.png（由 build_figures.py 从 harness_atlas.html 导出）
输出：
    Agent_Harness_对照教程_七样本横向对照.docx
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "source"
ASSETS = ROOT / "assets"
OUT = ROOT / "Agent_Harness_对照教程_七样本横向对照.docx"

FONT_CN_BODY = "宋体"
FONT_CN_HEAD = "黑体"
FONT_EN = "Times New Roman"
FONT_MONO = "Consolas"
FONT_QUOTE = "楷体"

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


def set_run_font(run, ascii_font, east_font, size, bold=False, color=(0, 0, 0), italic=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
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
    set_style_font(normal, FONT_EN, FONT_CN_BODY, 11.5)
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.45
    pf.space_before = Pt(0)
    pf.space_after = Pt(4)
    pf.first_line_indent = Pt(23)

    h1 = doc.styles["Heading 1"]
    set_style_font(h1, FONT_EN, FONT_CN_HEAD, 16, bold=True)
    h1.paragraph_format.space_before = Pt(14)
    h1.paragraph_format.space_after = Pt(8)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.first_line_indent = Pt(0)
    h1.paragraph_format.line_spacing = 1.25
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    h2 = doc.styles["Heading 2"]
    set_style_font(h2, FONT_EN, FONT_CN_HEAD, 13, bold=True)
    h2.paragraph_format.space_before = Pt(12)
    h2.paragraph_format.space_after = Pt(5)
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.first_line_indent = Pt(0)
    h2.paragraph_format.line_spacing = 1.25
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    h3 = doc.styles["Heading 3"]
    set_style_font(h3, FONT_EN, FONT_CN_HEAD, 11.5, bold=True)
    h3.paragraph_format.space_before = Pt(8)
    h3.paragraph_format.space_after = Pt(3)
    h3.paragraph_format.keep_with_next = True
    h3.paragraph_format.first_line_indent = Pt(0)
    h3.paragraph_format.line_spacing = 1.25
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # 引用 / 小字注释
    quote = doc.styles.add_style("Guide Note", WD_STYLE_TYPE.PARAGRAPH)
    quote.base_style = normal
    set_style_font(quote, FONT_EN, FONT_QUOTE, 10.5)
    qpf = quote.paragraph_format
    qpf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    qpf.first_line_indent = Pt(0)
    qpf.left_indent = Cm(0.4)
    qpf.line_spacing = 1.3
    qpf.space_before = Pt(2)
    qpf.space_after = Pt(4)
    add_paragraph_shading(quote.element, "F4F6F8")

    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(section, side, Cm(2.2))

    settings = doc.settings.element
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    settings.append(update_fields)
    return doc


def add_cover(doc: Document) -> None:
    def centered(text, size, bold, space_before, east=FONT_CN_HEAD, color=(0, 0, 0)):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.25
        run = p.add_run(text)
        set_run_font(run, FONT_EN, east, size, bold=bold, color=color)

    centered("Agent Harness 对照教程", 26, True, 150)
    centered("七个开源 Agent Harness 横向对照：从组成到选型", 14, False, 10)
    centered("PI Agent · DeepAgents · DSH / Cordis · OpenCode · DeerFlow · Codex CLI · Hermes Agent", 10.5, False, 14, east=FONT_CN_BODY, color=(60, 60, 60))
    centered("面向小白 · 不含代码 · 一章一图一表讲清一个 Harness 组成", 11, False, 90, east=FONT_CN_BODY)
    centered("配套交互图册：harness_atlas.html（单文件离线开放，27 张图 / 16 张可交互）", 10.5, False, 18, east=FONT_CN_BODY)
    centered("2026 年 12 月", 10.5, False, 18, east=FONT_CN_BODY)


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


def add_header(section) -> None:
    header = section.header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run("《Agent Harness 对照教程》· 七样本横向对照")
    set_run_font(run, FONT_EN, FONT_CN_BODY, 9, color=(110, 110, 110))


def add_toc_page(doc: Document) -> None:
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.first_line_indent = Pt(0)
    title.paragraph_format.space_before = Pt(6)
    title.paragraph_format.space_after = Pt(10)
    run = title.add_run("目　录")
    set_run_font(run, FONT_EN, FONT_CN_HEAD, 15, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing = 1.25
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
    placeholder.text = "打开文档时若提示更新域请选择“是”；或右键此处选择“更新域”，即可按篇、章生成带页码的目录。"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, sep, placeholder, end):
        field_run._r.append(node)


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

    if ncols == 3:
        # 七样本对照表：样本 | 做法 | 关键细节
        weights = [14, 40, 46]
    else:
        weights = [max(display_len(r[i]) for r in rows) for i in range(ncols)]
        weights = [min(max(w, 8), 46) for w in weights]
    # 七样本表固定列宽，避免 46 个样本行长短不一导致挤在一起
    if ncols == 3 and rows[0][0].strip() in ("样本", "样本名"):
        widths = [Cm(2.7), Cm(5.6), Cm(8.3)]
    else:
        total = sum(weights)
        widths = [Cm(16.6 * w / total) for w in weights]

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
            pf.line_spacing = 1.1
            pf.space_before = Pt(1)
            pf.space_after = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (ri == 0 or ci == 0) else WD_ALIGN_PARAGRAPH.LEFT
            add_inline_runs(p, value, size=9.5, bold=(ri == 0))
            if ri == 0:
                shade_cell(cell, "D9E2EC")
            elif ci == 0:
                shade_cell(cell, "F2F5F8")


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*\*)")


def add_inline_runs(p, text: str, size=11.5, bold=False, east=FONT_CN_BODY, color=(0, 0, 0)) -> None:
    for part in INLINE.split(text):
        if not part:
            continue
        if len(part) > 4 and part.startswith("**") and part.endswith("**"):
            run = p.add_run(part[2:-2])
            set_run_font(run, FONT_EN, east, size, bold=True, color=color)
        elif len(part) > 2 and part.startswith("`") and part.endswith("`"):
            run = p.add_run(part[1:-1])
            set_run_font(run, FONT_MONO, east, size - 1, bold=bold, color=color)
        elif len(part) > 2 and part.startswith("*") and part.endswith("*") and "*" not in part[1:-1]:
            run = p.add_run(part[1:-1])
            set_run_font(run, FONT_EN, east, size, bold=bold, color=color, italic=True)
        else:
            run = p.add_run(part)
            set_run_font(run, FONT_EN, east, size, bold=bold, color=color)


IMAGE = re.compile(r"^!\[(?P<alt>[^\]]*)\]\((?P<path>[^)]+)\)\s*$")


def add_image(doc: Document, alt: str, path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"图片不存在：{path}")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(path), width=Cm(16.2))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Pt(0)
    cap.paragraph_format.space_after = Pt(8)
    crun = cap.add_run(alt)
    set_run_font(crun, FONT_EN, FONT_CN_BODY, 9, color=(90, 90, 90))


def add_quote_line(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="Guide Note")
    add_inline_runs(p, text, size=10.5, east=FONT_QUOTE, color=(55, 65, 75))


def add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.first_line_indent = Pt(-12)
    p.paragraph_format.left_indent = Pt(23)
    p.paragraph_format.space_after = Pt(2)
    add_inline_runs(p, "• " + text, size=11.5)


def add_body_paragraph(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="Normal")
    add_inline_runs(p, text, size=11.5)


def render_markdown(doc: Document, text: str, state: dict) -> None:
    lines = text.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            block = []
            i += 1
            while i < n and not lines[i].startswith("```"):
                block.append(lines[i].rstrip())
                i += 1
            i += 1
            p = doc.add_paragraph(style="Normal")
            p.paragraph_format.first_line_indent = Pt(0)
            run = p.add_run("\n".join(block))
            set_run_font(run, FONT_MONO, FONT_CN_BODY, 9)
            continue

        m = IMAGE.match(stripped)
        if m:
            img_path = (SOURCE / m.group("path")).resolve()
            add_image(doc, m.group("alt").strip(), img_path)
            i += 1
            continue

        if line.startswith("|"):
            rows = []
            while i < n and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            add_table(doc, rows)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue

        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
            i += 1
            continue
        if line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
            i += 1
            continue
        if line.startswith("# "):
            heading = doc.add_heading(line[2:].strip(), level=1)
            if state["h1_seen"]:
                heading.paragraph_format.page_break_before = True
            state["h1_seen"] = True
            i += 1
            continue

        if line.startswith(">"):
            add_quote_line(doc, line.lstrip("> ").strip())
            i += 1
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            add_bullet(doc, stripped[2:].strip())
            i += 1
            continue

        if stripped in ("---", "***"):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            run = p.add_run("· · ·")
            set_run_font(run, FONT_EN, FONT_CN_BODY, 10, color=(150, 150, 150))
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue

        if stripped:
            # 连续普通行合并为一段
            buf = [stripped]
            i += 1
            while i < n:
                nxt = lines[i].strip()
                if (not nxt) or nxt.startswith(("#", "|", ">", "- ", "* ", "![", "```")):
                    break
                buf.append(nxt)
                i += 1
            add_body_paragraph(doc, " ".join(buf))
            continue

        i += 1


def main() -> None:
    doc = setup_document()
    add_cover(doc)

    toc_section = doc.add_section(WD_SECTION.NEW_PAGE)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(toc_section, side, Cm(2.2))
    add_toc_page(doc)

    body = doc.add_section(WD_SECTION.NEW_PAGE)
    for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
        setattr(body, side, Cm(2.2))
    add_header(body)
    add_page_number_footer(body)

    files = [
        SOURCE / "00_front.md",
        SOURCE / "part_0.md",
        SOURCE / "ch00_1.md", SOURCE / "ch00_2.md", SOURCE / "ch00_3.md", SOURCE / "ch00_4.md", SOURCE / "ch00_5.md",
        SOURCE / "part_1.md",
        SOURCE / "ch01_1.md", SOURCE / "ch01_2.md", SOURCE / "ch01_3.md", SOURCE / "ch01_4.md", SOURCE / "ch01_5.md",
        SOURCE / "part_2.md",
        SOURCE / "ch02_1.md", SOURCE / "ch02_2.md", SOURCE / "ch02_3.md", SOURCE / "ch02_4.md",
        SOURCE / "part_3.md",
        SOURCE / "ch03_1.md", SOURCE / "ch03_2.md", SOURCE / "ch03_3.md", SOURCE / "ch03_4.md", SOURCE / "ch03_5.md",
        SOURCE / "part_4.md",
        SOURCE / "ch04_1.md", SOURCE / "ch04_2.md", SOURCE / "ch04_3.md", SOURCE / "ch04_4.md",
        SOURCE / "part_5.md",
        SOURCE / "ch05_1.md", SOURCE / "ch05_2.md", SOURCE / "ch05_3.md", SOURCE / "ch05_4.md",
        SOURCE / "appendix_a.md", SOURCE / "appendix_b.md", SOURCE / "appendix_c.md", SOURCE / "appendix_d.md",
    ]
    missing = [str(p.name) for p in files if not p.is_file()]
    if missing:
        print("[warn] 缺失章节：", ", ".join(missing), file=sys.stderr)

    state = {"h1_seen": False}
    for path in files:
        if not path.is_file():
            continue
        render_markdown(doc, path.read_text(encoding="utf-8"), state)

    doc.save(OUT)
    print(f"已生成：{OUT}")


if __name__ == "__main__":
    main()