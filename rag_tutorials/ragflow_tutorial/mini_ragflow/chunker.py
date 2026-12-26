# -*- coding: utf-8 -*-
"""mini_ragflow.chunker —— 分块模板。

真实侧分块模板在 `internal/parser/splitter` 与 `internal/parser/chunk`，模板选择由
``parser_id`` 驱动（naive/qa/table/laws/manual/book/paper/one …，枚举见 entities）；
mini 用确定性规则复刻各模板的切分语义与 metadata 字段。
"""
import re
from typing import Any, Optional

from .embedding import estimate_tokens
from .entities import Chunk, Document
from .errors import ValidationError
from .deepdoc import ParsedDoc

CHUNK_METHODS: tuple[str, ...] = (
    "naive",
    "qa",
    "table",
    "laws",
    "manual",
    "book",
    "paper",
    "one",
)

# 模块内顺序计数器：chunk-id 按生成顺序递增（确定性，不使用随机数）。
_chunk_seq = 0


def _next_chunk_id() -> str:
    global _chunk_seq
    _chunk_seq += 1
    return f"chunk-{_chunk_seq:04d}"


def _make_chunk(
    doc: Document,
    content: str,
    page_num: int,
    method: str,
    title_path: str = "",
) -> Chunk:
    tokens = estimate_tokens(content)
    return Chunk(
        id=_next_chunk_id(),
        doc_id=doc.id,
        kb_id=doc.kb_id,
        content=content,
        content_with_weight=f"{doc.name}##{page_num}##{content}",
        doc_name=doc.name,
        page_num=page_num,
        positions=[[page_num, 0, 1, 0.0, 1.0]],
        tokens=tokens,
        metadata={
            "doc_id": doc.id,
            "kb_id": doc.kb_id,
            "doc_name": doc.name,
            "page_num": page_num,
            "chunk_method": method,
        },
        title_path=title_path,
    )


def _split_naive(
    doc: Document,
    parsed: ParsedDoc,
    chunk_token_num: int,
    overlap: int,
    method: str,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    cur_parts: list[str] = []
    cur_tokens = 0
    cur_page = 1
    overlap_chars = max(0, int(overlap / 0.7))

    def flush() -> None:
        nonlocal cur_parts, cur_tokens
        if not cur_parts:
            return
        content = "\n".join(cur_parts)
        chunks.append(_make_chunk(doc, content, cur_page, method))
        tail = content[-overlap_chars:] if overlap_chars and len(content) > overlap_chars else ""
        cur_parts = [tail] if tail else []
        cur_tokens = estimate_tokens(tail) if tail else 0

    for block in parsed.blocks:
        tk = estimate_tokens(block.text)
        if cur_tokens + tk > chunk_token_num and cur_parts:
            flush()
        cur_page = block.page_no
        cur_parts.append(block.text)
        cur_tokens += tk
    flush()
    return chunks


def _split_qa(doc: Document, parsed: ParsedDoc, method: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    pending_q: Optional[str] = None
    pending_page = 1
    for block in parsed.blocks:
        text = block.text.strip()
        if text.startswith("问：") or text.startswith("问:"):
            pending_q = text
            pending_page = block.page_no
        elif (text.startswith("答：") or text.startswith("答:")) and pending_q is not None:
            chunks.append(_make_chunk(doc, f"{pending_q}\n{text}", pending_page, method))
            pending_q = None
    if pending_q is not None:
        chunks.append(_make_chunk(doc, pending_q, pending_page, method))
    return chunks


def _split_table(doc: Document, parsed: ParsedDoc, method: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    for table in parsed.tables:
        if not table.rows:
            continue
        header = table.rows[0]
        for row in table.rows[1:]:
            content = " | ".join(header) + " :: " + " | ".join(row)
            chunks.append(_make_chunk(doc, content, table.page_no, method))
    return chunks


_LAWS_RE = re.compile(r"(第[一二三四五六七八九十百千0-9]+条)")


def _split_laws(doc: Document, parsed: ParsedDoc, method: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    current = ""
    current_page = 1
    for block in parsed.blocks:
        parts = _LAWS_RE.split(block.text)
        for part in parts:
            if _LAWS_RE.fullmatch(part or ""):
                if current:
                    chunks.append(_make_chunk(doc, current, current_page, method))
                current = part
                current_page = block.page_no
            else:
                current = f"{current}\n{part}".strip()
    if current:
        chunks.append(_make_chunk(doc, current, current_page, method))
    return chunks


def _split_heading(
    doc: Document,
    parsed: ParsedDoc,
    method: str,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    stack: list[str] = []
    current_parts: list[str] = []
    current_page = 1

    def flush() -> None:
        nonlocal current_parts
        if current_parts:
            content = "\n".join(current_parts)
            chunks.append(_make_chunk(doc, content, current_page, method, " / ".join(stack)))
            current_parts = []

    for block in parsed.blocks:
        text = block.text.strip()
        if text.startswith("## "):
            flush()
            stack[1:] = []
            stack.append(text[3:].strip())
        elif text.startswith("# "):
            flush()
            stack[:] = [text[2:].strip()]
        else:
            current_page = block.page_no
            current_parts.append(block.text)
    flush()
    return chunks


def _split_one(doc: Document, parsed: ParsedDoc, method: str) -> list[Chunk]:
    content = "\n".join(b.text for b in parsed.blocks)
    if not content:
        content = "\n".join(parsed.pages)
    page = parsed.blocks[0].page_no if parsed.blocks else 0
    return [_make_chunk(doc, content, page, method)] if content else []


def chunk_document(
    doc: Document,
    parsed: ParsedDoc,
    *,
    chunk_token_num: int = 128,
    overlap: int = 16,
    method: Optional[str] = None,
) -> list[Chunk]:
    """按模板把解析产物切成 Chunk 列表。

    Args:
        doc: 所属文档。
        parsed: DeepDoc 解析产物。
        chunk_token_num: naive 模板目标 token 窗口。
        overlap: naive 模板相邻块重叠 token 数。
        method: 分块模板；缺省取 ``doc.parser_id``。
    """
    method = method or doc.parser_id
    if method not in CHUNK_METHODS:
        raise ValidationError(f"unknown chunk method: {method}")

    if method == "naive":
        return _split_naive(doc, parsed, chunk_token_num, overlap, method)
    if method == "qa":
        return _split_qa(doc, parsed, method)
    if method == "table":
        return _split_table(doc, parsed, method)
    if method == "laws":
        return _split_laws(doc, parsed, method)
    if method in ("manual", "book", "paper"):
        return _split_heading(doc, parsed, method)
    return _split_one(doc, parsed, method)


def chunk_stats(chunks: list[Chunk]) -> dict[str, Any]:
    """分块统计：块数 / 总 token / 平均 / 最大 / 涉及页数。"""
    tokens = [c.tokens for c in chunks]
    return {
        "chunks": len(chunks),
        "tokens": sum(tokens),
        "avg_tokens": round(sum(tokens) / len(tokens), 4) if tokens else 0.0,
        "max_tokens": max(tokens) if tokens else 0,
        "pages": sorted({c.page_num for c in chunks}),
    }
