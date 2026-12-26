"""通用工具函数：分词、切句、聚合、哈希与命名转换。

真实侧 ``src/ragas/utils.py`` 提供字符串规范化、列名转换、统计辅助；分词 / 相似度
真实侧依赖 tiktoken 与 embedding，mini 用纯规则近似。所有函数纯标准库、确定性：
无随机、无时间戳；浮点聚合在 demo 层统一 ``round(x, 6)``。
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Iterable, Optional, Sequence

from . import config

_WORD_RE = re.compile(r"[a-zA-Z0-9_]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def is_nan(value: Any) -> bool:
    """判断是否为 NaN（只认 ``float('nan')``，None / 0 / "" 不算）。"""
    return isinstance(value, float) and math.isnan(value)


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """把数值夹到 ``[low, high]``；NaN 原样返回。"""
    if is_nan(value):
        return value
    return max(low, min(high, value))


def camel_to_snake(name: str) -> str:
    """驼峰 / PascalCase 转 snake_case（对应真实侧 ``camel_to_snake``）。"""
    if not name:
        return name
    s1 = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    s2 = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1)
    return s2.replace("-", "_").lower()


def stable_hash(text: str, length: int = 16) -> str:
    """SHA-256 截断确定性哈希，用于缓存键与向量分桶。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def tokenize(text: Optional[str]) -> list[str]:
    """粗分词：英文词小写化、中文按单字切分，过滤停用词与空串（保序）。"""
    if not text:
        return []
    tokens: list[str] = []
    for match in _WORD_RE.finditer(text.lower()):
        word = match.group(0)
        if word not in config.STOPWORDS:
            tokens.append(word)
    for char in _CJK_RE.findall(text):
        if char not in config.STOPWORDS:
            tokens.append(char)
    return tokens


def entity_set(text: Optional[str]) -> set[str]:
    """抽取实体 token 集合（英文词 ≥2 字符或单字中文；用于实体召回比对）。"""
    if not text:
        return set()
    entities: set[str] = set()
    for match in _WORD_RE.finditer(text.lower()):
        word = match.group(0)
        if len(word) >= config.MIN_ENTITY_CHARS and word not in config.STOPWORDS:
            entities.add(word)
    entities.update(c for c in _CJK_RE.findall(text) if c not in config.STOPWORDS)
    return entities


def split_sentences(text: Optional[str]) -> list[str]:
    """按中英文句读切句，去除首尾空白与空句。"""
    if not text:
        return []
    parts = re.split(rf"[{re.escape(config.SENTENCE_DELIMITERS)}]", text)
    return [part.strip() for part in parts if part and part.strip()]


def split_claims(response: Optional[str]) -> list[str]:
    """回答拆为 claim 列表（Faithfulness 输入；口径同 ``split_sentences``）。"""
    return split_sentences(response)


def token_overlap_ratio(claim_tokens: Sequence[str], context_tokens: Sequence[str]) -> float:
    """claim token 被 context 覆盖比例（命中数 / claim 数）；claim 为空返回 0。"""
    if not claim_tokens:
        return 0.0
    context_set = set(context_tokens)
    return sum(1 for tok in claim_tokens if tok in context_set) / len(claim_tokens)


def mean(values: Iterable[Optional[float]]) -> float:
    """求均值，过滤 NaN；全为空返回 ``float('nan')``。"""
    valid = [v for v in values if v is not None and not is_nan(v)]
    return sum(valid) / len(valid) if valid else float("nan")


def f1_score(tp: int, fp: int, fn: int) -> float:
    """由 TP/FP/FN 计算 F1（精度与召回均为 0 时返回 0）。"""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    if precision + recall == 0.0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def round6(value: Optional[float]) -> float:
    """demo / 快照统一保留 6 位小数；NaN 原样返回。"""
    if value is None or is_nan(value):
        return float("nan")
    return round(float(value), 6)
