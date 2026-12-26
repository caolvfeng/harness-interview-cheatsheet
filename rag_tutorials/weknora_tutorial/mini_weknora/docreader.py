"""DocReader 解析：文档 → Markdown + 表格 + 图片 + OCR 事件。

真实源码锚点
------------
- Python gRPC 解析服务在 ``docreader/``（``docreader/main.py``、``parser/``、
  ``splitter/``、``preprocess.py``）；真实侧对接 OCR、版面分析、PDF/Office 等。
- 块结构与图片抽取对应 ``docreader/models`` 中的解析结果模型。

mini 简化点
-----------
- 只支持 ``.md/.txt/.html/.csv``；不做真实 OCR、PDF 版面识别、Office 转换。
- HTML→Markdown 仅处理标题 / 列表 / 表格 / 段落；图片用 ``![alt](src)`` 抽取。
- OCR 是确定性小词表 stub（``HANDWRITTEN_OCR``），演示「手写/低质识别后纠错」的位置。
"""

from __future__ import annotations

import csv
import html as html_mod
import io
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .entities import ParsedKind
from .errors import ValidationError

#: 演示级 OCR 纠错词表（手写字符 / 常见误识别），key 为误识别形态，value 为纠正值。
HANDWRITTEN_OCR: Dict[str, str] = {
    "O": "0",
    "l": "1",
    "I": "1",
    "S": "5",
    "B": "8",
    "Z": "2",
}

_IMG_RE = re.compile(r"!\s*\[(?P<alt>[^\]]*)\]\((?P<src>[^)]+)\)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class ParsedDocument:
    """解析结果。

    Attributes:
        kind: 源文件种类。
        markdown: 归一化后的 Markdown 文本。
        tables: 表格列表，每项为二维 list[list[str]]。
        images: 图片列表 [{alt, src}]。
        blocks: 顶层块列表（段落 / 标题 / 表格行）。
        ocr_events: OCR 纠错事件列表 [{from, to, position}]。
        error: 解析失败原因（成功为空串）。
    """

    kind: str = ParsedKind.UNKNOWN.value
    markdown: str = ""
    tables: List[List[List[str]]] = field(default_factory=list)
    images: List[Dict[str, str]] = field(default_factory=list)
    blocks: List[str] = field(default_factory=list)
    ocr_events: List[Dict[str, str]] = field(default_factory=list)
    error: str = ""


def _detect_kind(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in ("md", "markdown"):
        return ParsedKind.MARKDOWN.value
    if ext == "txt":
        return ParsedKind.TEXT.value
    if ext == "html" or ext == "htm":
        return ParsedKind.HTML.value
    if ext == "csv":
        return ParsedKind.CSV.value
    return ParsedKind.UNKNOWN.value


def ocr_fix(text: str) -> tuple[str, List[Dict[str, str]]]:
    """对文本跑确定性 OCR 纠错词表，返回 (纠正后文本, 事件列表)。

    按行处理，保留 Markdown 的换行结构；仅纠正纯字母独立形态，避免误伤英文单词。
    """
    events: List[Dict[str, str]] = []
    fixed_lines: List[str] = []
    for line in text.splitlines():
        tokens = line.split()
        out: List[str] = []
        for idx, tok in enumerate(tokens):
            bare = tok.strip(".,;:")
            if bare in HANDWRITTEN_OCR:
                events.append({"from": bare, "to": HANDWRITTEN_OCR[bare], "position": str(idx)})
                tok = HANDWRITTEN_OCR[bare] + tok[len(bare):]
            out.append(tok)
        fixed_lines.append(" ".join(out))
    return "\n".join(fixed_lines), events


def html_to_markdown(source: str) -> str:
    """极简 HTML→Markdown：h1-h6 / ul-li / table / p。"""
    if not source:
        return ""
    text = html_mod.unescape(source)
    lines: List[str] = []
    # 表格
    table_blocks = re.findall(r"<table[^>]*>(.*?)</table>", text, re.S | re.I)
    for blk in table_blocks:
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", blk, re.S | re.I)
        table: List[List[str]] = []
        for row in rows:
            cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S | re.I)
            table.append([html_mod.unescape(_TAG_RE.sub("", c)).strip() for c in cells])
        if table:
            header = table[0]
            lines.append("| " + " | ".join(header) + " |")
            lines.append("|" + " | ".join(["---"] * len(header)) + "|")
            for row in table[1:]:
                lines.append("| " + " | ".join(row) + " |")
    text = re.sub(r"<table[^>]*>.*?</table>", "", text, flags=re.S | re.I)
    for level in range(1, 7):
        text = re.sub(
            rf"<h{level}[^>]*>(.*?)</h{level}>",
            lambda m, lv=level: "\n" + "#" * lv + " " + m.group(1).strip() + "\n",
            text,
            flags=re.S | re.I,
        )
    text = re.sub(r"<li[^>]*>(.*?)</li>", r"- \1\n", text, flags=re.S | re.I)
    text = re.sub(r"<p[^>]*>(.*?)</p>", r"\1\n", text, flags=re.S | re.I)
    text = _TAG_RE.sub("", text)
    text = html_mod.unescape(text)
    for raw in text.splitlines():
        raw = raw.rstrip()
        if raw.strip():
            lines.append(raw)
    return "\n\n".join(lines)


def extract_tables(text: str) -> List[List[List[str]]]:
    """从 Markdown 文本抽取管道表格。"""
    tables: List[List[List[str]]] = []
    current: List[List[str]] = []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if set("".join(cells)) <= {"-", ":"}:
                continue
            current.append(cells)
        else:
            if current:
                tables.append(current)
                current = []
    if current:
        tables.append(current)
    return tables


def extract_images(md: str) -> List[Dict[str, str]]:
    """抽取 Markdown 中的 ``![alt](src)`` 图片。"""
    images: List[Dict[str, str]] = []
    for match in _IMG_RE.finditer(md or ""):
        images.append({"alt": match.group("alt"), "src": match.group("src")})
    return images


def _parse_csv(content: str) -> ParsedDocument:
    rows = list(csv.reader(io.StringIO(content)))
    if not rows:
        return ParsedDocument(kind=ParsedKind.CSV.value, error="empty csv")
    tables = [rows]
    header, body = rows[0], rows[1:]
    lines = ["| " + " | ".join(header) + " |", "|" + " | ".join(["---"] * len(header)) + "|"]
    for row in body:
        lines.append("| " + " | ".join(row) + " |")
    return ParsedDocument(
        kind=ParsedKind.CSV.value,
        markdown="\n".join(lines),
        tables=tables,
        blocks=[r[0] for r in body if r],
    )


def parse_document(name: str, content: str, ocr: bool = True) -> ParsedDocument:
    """解析入口：按扩展名分派，产出 :class:`ParsedDocument`。

    解析异常不抛出，而是写入 ``error`` 字段（对齐真实服务「单文件失败不拖垮批次」）。
    """
    kind = _detect_kind(name)
    if kind == ParsedKind.UNKNOWN.value:
        return ParsedDocument(kind=kind, error=f"unsupported file: {name}")
    try:
        if kind == ParsedKind.HTML.value:
            markdown = html_to_markdown(content)
        elif kind == ParsedKind.CSV.value:
            return _parse_csv(content)
        else:
            markdown = content
        ocr_events: List[Dict[str, str]] = []
        if ocr:
            markdown, ocr_events = ocr_fix(markdown)
        tables = extract_tables(markdown)
        images = extract_images(markdown)
        blocks = [b for b in markdown.split("\n\n") if b.strip()]
        return ParsedDocument(
            kind=kind,
            markdown=markdown,
            tables=tables,
            images=images,
            blocks=blocks,
            ocr_events=ocr_events,
        )
    except Exception as exc:  # noqa: BLE001 - 解析失败归一到 error 字段
        return ParsedDocument(kind=kind, error=f"parse failed: {exc}")
