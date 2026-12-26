"""分块策略与知识建模。

真实源码锚点
------------
- 分块配置在 ``internal/types/knowledgebase.go`` 的 ``ChunkingConfig``；
  真实侧 fixed/heading/父子/FAQ/表格等策略与 ``docreader/splitter/`` 对应。
- Chunk 类型常量见 ``internal/types/chunk.go#L13-L39``（parent_text 仅做上下文，不向量化）。

mini 简化点
-----------
- 五种策略：``fixed`` / ``heading`` / ``parent_child`` / ``faq`` / ``table``。
- ``parent_child`` 同时产出 parent（大块，kind=parent_text）与 child（小块），
  child 的 ``parent_id`` 指向 parent id。
- tokens 用字符长度近似（不接真实分词器）；heading_path 记录标题层级。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .docreader import ParsedDocument
from .entities import Chunk, ChunkType, ParsedKind
from .errors import ValidationError

#: 支持的分块策略名。
STRATEGIES: Tuple[str, ...] = ("fixed", "heading", "parent_child", "faq", "table")

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_FAQ_Q_RE = re.compile(r"^(?:Q[：:]\s*)(.+)$", re.I)
_FAQ_A_RE = re.compile(r"^(?:A[：:]\s*)(.+)$", re.I)

#: 进程内全局递增序号，保证跨文档/跨摄取的 chunk 与 parent id 唯一、确定性。
_CHUNK_SEQ = 0


def _next_seq() -> int:
    global _CHUNK_SEQ
    _CHUNK_SEQ += 1
    return _CHUNK_SEQ


@dataclass
class ChunkConfig:
    """分块配置。"""

    strategy: str = "heading"
    chunk_size: int = 300
    overlap: int = 50
    separators: List[str] = field(default_factory=lambda: ["\n\n", "\n", ". "])
    parent_size: int = 600  # parent_child 父块目标长度

    def __post_init__(self) -> None:
        if self.overlap >= self.chunk_size:
            raise ValidationError("overlap must be smaller than chunk_size")
        if self.chunk_size <= 0:
            raise ValidationError("chunk_size must be positive")


def heading_path(lines: List[str]) -> List[str]:
    """从文本行中累积当前 heading 路径。"""
    path: List[str] = []
    for line in lines:
        match = _HEADING_RE.match(line.strip())
        if match:
            level = len(match.group(1))
            path = path[: level - 1]
            path.append(match.group(2).strip())
    return path


def _split_fixed(text: str, size: int, overlap: int) -> List[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]
    out: List[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        out.append(text[start:end])
        if end >= len(text):
            break
        # 防御：即使 overlap 异常，推进量至少 1，避免死循环。
        start = max(start + 1, end - overlap)
    return out


def _split_by_heading(text: str) -> List[Tuple[List[str], str]]:
    """按标题切分，返回 (heading_path, body) 列表。"""
    sections: List[Tuple[List[str], str]] = []
    current_heading: List[str] = []
    buf: List[str] = []
    for line in text.splitlines():
        match = _HEADING_RE.match(line.strip())
        if match:
            if buf:
                sections.append((list(current_heading), "\n".join(buf).strip()))
                buf = []
            level = len(match.group(1))
            current_heading = current_heading[: level - 1]
            current_heading.append(match.group(2).strip())
            buf.append(line)
        else:
            buf.append(line)
    if buf:
        sections.append((list(current_heading), "\n".join(buf).strip()))
    return [(h, b) for h, b in sections if b]


def faq_pairs_from_md(md: str) -> List[Dict[str, str]]:
    """从 Markdown 抽取 FAQ 对：相邻 Q/A 行。"""
    pairs: List[Dict[str, str]] = []
    pending_q = ""
    for line in md.splitlines():
        q = _FAQ_Q_RE.match(line.strip())
        a = _FAQ_A_RE.match(line.strip())
        if q:
            pending_q = q.group(1).strip()
        elif a and pending_q:
            pairs.append({"question": pending_q, "answer": a.group(1).strip()})
            pending_q = ""
    return pairs


def make_parent_child(
    children: List[Dict[str, Any]], chunk_size: int, parent_size: int
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """把 child 按 ``parent_size`` 聚合成 parent，回填 child.parent_id。

    Args:
        children: 每项含 ``content`` 等字段；函数就地补充 ``parent_id``。
    Returns:
        ``(parents, children)``：parents 为大块字典列表，children 已回填父子关联。
    """
    parents: List[Dict[str, Any]] = []
    groups: List[List[Dict[str, Any]]] = []
    current: List[Dict[str, Any]] = []
    current_len = 0
    for child in children:
        if current and current_len + len(child["content"]) > parent_size:
            groups.append(current)
            current = []
            current_len = 0
        current.append(child)
        current_len += len(child["content"])
    if current:
        groups.append(current)
    for p_idx, group in enumerate(groups):
        parent_id = f"parent-{p_idx + 1}"
        parents.append({"content": "\n".join(c["content"] for c in group), "parent_id": ""})
        for child in group:
            child["parent_id"] = parent_id
    return parents, children


def _new_chunk(
    tenant_id: str,
    kb_id: str,
    knowledge_id: str,
    content: str,
    parent_id: str,
    heading_path: List[str],
    kind: str,
    metadata: Dict[str, Any],
) -> Chunk:
    """分配全局唯一 chunk id（``chk-0001`` 起，进程内递增）并构造 Chunk。"""
    seq = _next_seq()
    return Chunk(
        id=f"chk-{seq:04d}",
        tenant_id=tenant_id,
        kb_id=kb_id,
        knowledge_id=knowledge_id,
        content=content,
        parent_id=parent_id,
        heading_path=list(heading_path),
        kind=kind,
        metadata=dict(metadata),
        tokens=len(content),
        index_text=" ".join(heading_path) + " " + content,
    )


def chunk_document(
    parsed: ParsedDocument,
    config: ChunkConfig,
    tenant_id: str = "",
    kb_id: str = "",
    knowledge_id: str = "",
) -> List[Chunk]:
    """按配置把解析结果切成 Chunk 列表。

    chunk id 在进程内全局唯一（跨文档不撞号）；``parent_child`` 策略下 parent 的
    chunk id 同时作为 child 的 ``parent_id`` 关联键。
    """
    if config.strategy not in STRATEGIES:
        raise ValueError(f"unknown chunk strategy: {config.strategy}")
    chunks: List[Chunk] = []
    md = parsed.markdown

    if config.strategy == "fixed":
        for text in _split_fixed(md, config.chunk_size, config.overlap):
            chunks.append(_new_chunk(tenant_id, kb_id, knowledge_id, text, "", [], ChunkType.TEXT.value, {}))

    elif config.strategy == "heading":
        for heading, body in _split_by_heading(md):
            for text in _split_fixed(body, config.chunk_size, config.overlap):
                chunks.append(_new_chunk(tenant_id, kb_id, knowledge_id, text, "", heading, ChunkType.TEXT.value, {}))

    elif config.strategy == "parent_child":
        children: List[Dict[str, Any]] = []
        parent_idx = 0
        for heading, body in _split_by_heading(md):
            pieces = _split_fixed(body, config.chunk_size, config.overlap)
            for piece in pieces:
                if children and len("\n".join(c["content"] for c in children)) + len(piece) > config.parent_size:
                    parent_idx += 1
                children.append({
                    "content": piece,
                    "heading_path": heading,
                    "_parent_idx": parent_idx,
                })
        parents: Dict[int, List[str]] = {}
        for child in children:
            parents.setdefault(child["_parent_idx"], []).append(child["content"])
        parent_ids: Dict[int, str] = {}
        for p_idx, contents in parents.items():
            parent = _new_chunk(tenant_id, kb_id, knowledge_id, "\n".join(contents), "", [], ChunkType.PARENT_TEXT.value, {"aggregated": True})
            parent_ids[p_idx] = parent.id
            chunks.append(parent)
        for child in children:
            chunks.append(_new_chunk(
                tenant_id, kb_id, knowledge_id, child["content"],
                parent_ids[child["_parent_idx"]], child["heading_path"], ChunkType.TEXT.value, {},
            ))

    elif config.strategy == "faq":
        for pair in faq_pairs_from_md(md):
            content = f"Q: {pair['question']}\nA: {pair['answer']}"
            chunks.append(_new_chunk(tenant_id, kb_id, knowledge_id, content, "", [pair["question"]], ChunkType.FAQ.value, {"question": pair["question"]}))

    elif config.strategy == "table":
        for t_idx, table in enumerate(parsed.tables):
            for r_idx, row in enumerate(table):
                chunks.append(_new_chunk(tenant_id, kb_id, knowledge_id, " | ".join(row), "", [f"table-{t_idx + 1}"], ChunkType.TABLE_SUMMARY.value, {"table": t_idx, "row": r_idx}))

    return chunks
