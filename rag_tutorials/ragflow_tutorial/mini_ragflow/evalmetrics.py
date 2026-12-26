# -*- coding: utf-8 -*-
"""mini_ragflow.evalmetrics —— 解析 / 检索 / 生成评测指标。

真实侧评测在 `internal/observability` 与评测脚本（hit@k、recall、MRR、忠实度、引用准确率、
拒答准确率）；mini 复刻确定性版本，所有浮点统一 ``round(x, 4)``。
"""
import re
from typing import Any, Sequence

from .embedding import tokenize

_CJK_RE = re.compile(r"[一-鿿]+")


def _round(value: float) -> float:
    return round(value, 4)


def hit_at_k(gold_ids: set[str], retrieved: list[str], k: int) -> float:
    """Top-k 内是否命中任一黄金分块：命中 1.0，否则 0.0。"""
    top = retrieved[:k]
    return _round(1.0 if any(g in gold_ids for g in top) else 0.0)


def recall_at_k(gold_ids: set[str], retrieved: list[str], k: int) -> float:
    """黄金分块在 Top-k 内的召回比例。"""
    if not gold_ids:
        return 0.0
    top = set(retrieved[:k])
    return _round(len(gold_ids & top) / len(gold_ids))


def mrr(gold_ids: set[str], retrieved: list[str]) -> float:
    """首个黄金命中的倒数排名；未命中 0.0。"""
    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in gold_ids:
            return _round(1.0 / rank)
    return 0.0


def _cjk_bigrams(text: str) -> set[str]:
    bigrams: set[str] = set()
    for run in _CJK_RE.findall(text):
        if len(run) == 1:
            bigrams.add(run)
        bigrams.update(run[i:i + 2] for i in range(len(run) - 1))
    return bigrams


def faithfulness(answer: str, contexts: Sequence[str]) -> float:
    """答案中 CJK 二元组在上下文集合中的覆盖率。"""
    answer_grams = _cjk_bigrams(answer)
    if not answer_grams:
        return 0.0
    context_grams = set()
    for ctx in contexts:
        context_grams.update(_cjk_bigrams(ctx))
    covered = answer_grams & context_grams
    return _round(len(covered) / len(answer_grams))


def citation_accuracy(citations: list[dict[str, Any]], gold_pairs: list[tuple[str, int]]) -> float:
    """引用与黄金 (chunk_id, page_num) 对的匹配比例。"""
    if not gold_pairs:
        return 0.0
    gold = set(gold_pairs)
    matched = 0
    for citation in citations:
        pair = (citation.get("chunk_id"), citation.get("page_num"))
        if pair in gold:
            matched += 1
    return _round(matched / len(gold_pairs))


def parse_quality(gold_types: list[str], parsed_types: list[str]) -> float:
    """顺序对齐位置上类型一致的比例。"""
    if not gold_types:
        return 0.0
    length = min(len(gold_types), len(parsed_types))
    equal = sum(1 for i in range(length) if gold_types[i] == parsed_types[i])
    return _round(equal / len(gold_types))


def chunk_coverage(chunks_text: list[str], doc_text: str) -> float:
    """分块 token 对原文 token 的覆盖比例。"""
    doc_tokens = set(tokenize(doc_text))
    if not doc_tokens:
        return 0.0
    chunk_tokens: set[str] = set()
    for text in chunks_text:
        chunk_tokens.update(tokenize(text))
    return _round(len(doc_tokens & chunk_tokens) / len(doc_tokens))


def refusal_accuracy(labels: list[bool], predicted: list[bool]) -> float:
    """拒答判定与黄金标签的一致比例。"""
    if not labels:
        return 0.0
    length = min(len(labels), len(predicted))
    equal = sum(1 for i in range(length) if labels[i] == predicted[i])
    return _round(equal / len(labels))
