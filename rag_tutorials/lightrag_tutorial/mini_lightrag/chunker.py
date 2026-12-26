"""文档分块策略。

真实源码锚点
------------
- 真实 LightRAG 的分块器在 ``lightrag/chunker/``：``fix``（定长滑窗）、
  ``recursive_character``（递归字符切分）、``semantic_vector``（向量语义分块）、
  ``paragraph_semantic``（段落语义分块），注册表见 ``registry.py``；
  token 口径见 ``token_size.py``。

mini 简化点
-----------
- 不接模型语义分块：``vector`` 策略退化为按词项滑窗；所有策略输出同样的
  ``Chunk`` 结构，片段编号由 ``pipeline`` 统一分配，本模块只产出正文与顺序。
- 确定性：切分结果只取决于输入文本与配置，不依赖任何随机数或时钟。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

from .errors import ValidationError
from .types import Chunk, estimate_tokens

STRATEGY_FIX = "fix"
STRATEGY_RECURSIVE = "recursive"
STRATEGY_VECTOR = "vector"
STRATEGY_PARAGRAPH = "paragraph"

#: 支持的分块策略注册表（对应真实侧 chunker ``registry``）。
STRATEGIES: List[str] = [
    STRATEGY_FIX,
    STRATEGY_RECURSIVE,
    STRATEGY_VECTOR,
    STRATEGY_PARAGRAPH,
]


@dataclass
class ChunkConfig:
    """分块配置，对应真实侧 chunker 配置项。

    Attributes:
        chunk_size: 单块字符 / 词项上限。
        chunk_overlap: 相邻块重叠量，必须小于 ``chunk_size``。
    """

    chunk_size: int = 1200
    chunk_overlap: int = 100

    def validate(self) -> None:
        """校验配置合法性，失败抛 ``ValidationError``（固定文案）。"""
        if self.chunk_size <= 0:
            raise ValidationError("chunk_size must be positive")
        if self.chunk_overlap >= self.chunk_size:
            raise ValidationError("overlap must be smaller than chunk_size")
        if self.chunk_overlap < 0:
            raise ValidationError("chunk_overlap must be non-negative")


def _split_sentences(text: str) -> List[str]:
    """按中英文句读切句，保留标点；空句丢弃。"""
    parts = re.split(r"(?<=[。！？!?；;])", text)
    return [p.strip() for p in parts if p and p.strip()]


def _fix_windows(text: str, size: int, overlap: int) -> List[str]:
    """定长字符滑窗（``fix`` 策略核心）。"""
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]
    step = size - overlap
    windows: List[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        windows.append(text[start:end].strip())
        if end == len(text):
            break
        start += step
    return [w for w in windows if w]


def _recursive_split(text: str, size: int, overlap: int) -> List[str]:
    """递归：先段落、再句子打包；超长句退回定长滑窗。"""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[str] = []
    for para in paragraphs:
        if len(para) <= size:
            chunks.append(para)
            continue
        sentences = _split_sentences(para)
        buf = ""
        for sent in sentences:
            if len(sent) > size:
                if buf:
                    chunks.append(buf)
                    buf = ""
                chunks.extend(_fix_windows(sent, size, overlap))
                continue
            if len(buf) + len(sent) + 1 <= size:
                buf = f"{buf} {sent}".strip()
            else:
                chunks.append(buf)
                buf = sent
        if buf:
            chunks.append(buf)
    return chunks


def _vector_windows(text: str, size: int, overlap: int) -> List[str]:
    """按词项滑窗（``vector`` 策略教学镜像：真实侧按 embedding 边界切分）。"""
    tokens = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]|[^\s\w]", text.lower())
    if not tokens:
        return []
    if len(tokens) <= size:
        return [text.strip()]
    step = size - overlap
    windows: List[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + size, len(tokens))
        windows.append(" ".join(tokens[start:end]))
        if end == len(tokens):
            break
        start += step
    return [w for w in windows if w]


def _paragraph_split(text: str, size: int) -> List[str]:
    """段落聚合：段落原样保留，超长段落定长拆分。"""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[str] = []
    for para in paragraphs:
        if len(para) <= size:
            chunks.append(para)
        else:
            chunks.extend(_fix_windows(para, size, size // 10))
    return chunks


def chunk_document(
    text: str,
    strategy: str = STRATEGY_FIX,
    config: Optional[ChunkConfig] = None,
) -> List[Chunk]:
    """把一篇文档切为片段列表（片段 id / doc_id 留空，由引擎回填）。

    对应真实侧 ``chunker.registry`` 按策略名分发到具体切分器。

    Args:
        text: 文档正文。
        strategy: ``fix`` / ``recursive`` / ``vector`` / ``paragraph``。
        config: 分块配置；缺省使用默认值。

    Raises:
        ValidationError: 未知策略，或 overlap >= chunk_size（固定文案）。
    """
    cfg = config or ChunkConfig()
    cfg.validate()
    if strategy not in STRATEGIES:
        raise ValidationError(f"unknown chunk strategy: {strategy}")

    if strategy == STRATEGY_FIX:
        pieces = _fix_windows(text, cfg.chunk_size, cfg.chunk_overlap)
    elif strategy == STRATEGY_RECURSIVE:
        pieces = _recursive_split(text, cfg.chunk_size, cfg.chunk_overlap)
    elif strategy == STRATEGY_VECTOR:
        pieces = _vector_windows(text, cfg.chunk_size, cfg.chunk_overlap)
    else:
        pieces = _paragraph_split(text, cfg.chunk_size)

    chunks: List[Chunk] = []
    for order, piece in enumerate(pieces):
        piece = piece.strip()
        if not piece:
            continue
        chunks.append(
            Chunk(
                id="",
                content=piece,
                tokens=estimate_tokens(piece),
                doc_id="",
                chunk_order=order,
            )
        )
    return chunks
