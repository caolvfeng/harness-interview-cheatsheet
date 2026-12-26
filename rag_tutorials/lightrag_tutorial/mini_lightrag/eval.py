"""评测指标：抽取质量、检索覆盖、忠实度代理、引用覆盖。

真实源码锚点
------------
- 真实 LightRAG 评测在 ``lightrag/evaluation/``：``eval_rag_quality.py`` 对接
  ragas（faithfulness / answer relevancy），``offline_retrieval_check.py`` 做
  离线检索召回检查；抽取质量指标在教程侧自行统计。

mini 简化点
-----------
- 全部为确定性字符串集合指标，不接 ragas / LLM 评判；``faithfulness_proxy``
  是教学代理指标（实词覆盖比例），不是真实 ragas faithfulness，讲义中须注明。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

_WORD = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


def _entity_names(items: Sequence[Any]) -> Set[str]:
    names: Set[str] = set()
    for item in items:
        if isinstance(item, dict):
            name = str(item.get("name", "")).strip().lower()
        else:
            name = str(item).strip().lower()
        if name:
            names.add(name)
    return names


def _relation_keys(items: Sequence[Any]) -> Set[Tuple[str, str]]:
    keys: Set[Tuple[str, str]] = set()
    for item in items:
        if isinstance(item, dict):
            src = str(item.get("src", "")).strip().lower()
            tgt = str(item.get("tgt", "")).strip().lower()
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            src, tgt = str(item[0]).strip().lower(), str(item[1]).strip().lower()
        else:
            continue
        if src and tgt:
            keys.add((src, tgt))
    return keys


def precision_recall(gold: Set[Any], pred: Set[Any]) -> Tuple[float, float]:
    """精确率 / 召回率（集合口径，空集合召回记 0）。"""
    if not pred:
        return 0.0, 0.0
    if not gold:
        return 0.0, 0.0
    hit = len(gold & pred)
    return hit / len(pred), hit / len(gold)


def f1_score(precision: float, recall: float) -> float:
    """F1（P、R 均为 0 时记 0）。"""
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 6)


def entity_names(items: Sequence[Any]) -> Set[str]:
    """公开包装：实体名集合（小写、去空）。"""
    return _entity_names(items)


def relation_keys(items: Sequence[Any]) -> Set[Tuple[str, str]]:
    """公开包装：关系端点集合。"""
    return _relation_keys(items)


def extraction_report(gold: Dict[str, Any], pred: Dict[str, Any]) -> Dict[str, float]:
    """抽取质量报告：实体 / 关系的 P、R、F1、覆盖、重复率。

    Args:
        gold: ``{"entities": [...], "relations": [...]}`` 金标准。
        pred: 同结构预测结果。

    Returns:
        含 ``entity_precision/recall/f1``、``relation_precision/recall/f1``、
        ``coverage``（金标准被预测覆盖比例）、``duplicate_rate``（预测重复率）。
    """
    gold_ent = _entity_names(gold.get("entities", []))
    pred_ent = _entity_names(pred.get("entities", []))
    gold_rel = _relation_keys(gold.get("relations", []))
    pred_rel = _relation_keys(pred.get("relations", []))

    ent_p, ent_r = precision_recall(gold_ent, pred_ent)
    rel_p, rel_r = precision_recall(gold_rel, pred_rel)

    total_gold = len(gold_ent) + len(gold_rel)
    total_hit = len(gold_ent & pred_ent) + len(gold_rel & pred_rel)
    coverage = round(total_hit / total_gold, 6) if total_gold else 0.0

    pred_ent_raw = list(_entity_names_raw(pred.get("entities", [])))
    duplicate_rate = (
        round((len(pred_ent_raw) - len(set(pred_ent_raw))) / len(pred_ent_raw), 6)
        if pred_ent_raw
        else 0.0
    )

    return {
        "entity_precision": round(ent_p, 6),
        "entity_recall": round(ent_r, 6),
        "entity_f1": f1_score(ent_p, ent_r),
        "relation_precision": round(rel_p, 6),
        "relation_recall": round(rel_r, 6),
        "relation_f1": f1_score(rel_p, rel_r),
        "coverage": coverage,
        "duplicate_rate": duplicate_rate,
    }


def _entity_names_raw(items: Sequence[Any]) -> List[str]:
    names: List[str] = []
    for item in items:
        name = str(item.get("name", "")).strip().lower() if isinstance(item, dict) else str(item).strip().lower()
        if name:
            names.append(name)
    return names


def retrieval_report(mode_runs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """五种模式检索对比报告。

    Args:
        mode_runs: 每条 ``{"mode": str, "retrieved": int, "relevant": int,
            "hits": int}``；``relevant`` 为该命中间集中命中的相关条目数。

    Returns:
        每模式 recall@k / precision，以及全模式均值；键按模式排序。
    """
    report: Dict[str, Any] = {}
    recalls: List[float] = []
    precisions: List[float] = []
    for run in sorted(mode_runs, key=lambda r: str(r.get("mode", ""))):
        mode = str(run.get("mode", "unknown"))
        retrieved = int(run.get("retrieved", 0))
        relevant = int(run.get("relevant", 0))
        recall = round(relevant / retrieved, 6) if retrieved else 0.0
        precision = round(relevant / retrieved, 6) if retrieved else 0.0
        report[mode] = {"retrieved": retrieved, "relevant": relevant, "recall": recall, "precision": precision}
        recalls.append(recall)
        precisions.append(precision)
    report["mean"] = {
        "recall": round(sum(recalls) / len(recalls), 6) if recalls else 0.0,
        "precision": round(sum(precisions) / len(precisions), 6) if precisions else 0.0,
    }
    return report


def _content_words(text: str) -> Set[str]:
    return set(_WORD.findall(text.lower()))


def faithfulness_proxy(answer: str, contexts: List[str]) -> float:
    """忠实度代理指标：答案实词被上下文覆盖的比例。

    教学说明：本指标只统计答案中的词项是否出现在上下文拼合文本里，
    是 ``token overlap`` 式确定性代理，**不是** ragas faithfulness（后者需要
    LLM 判断答案论断是否被上下文支撑）；mini 不联网，无法计算真实指标。

    Returns:
        覆盖比例 [0,1]，四舍五入 6 位；答案无实词时记 1.0（无法判定）。
    """
    answer_words = _content_words(answer)
    if not answer_words:
        return 1.0
    context_words: Set[str] = set()
    for ctx in contexts:
        context_words |= _content_words(ctx)
    covered = sum(1 for word in answer_words if word in context_words)
    return round(covered / len(answer_words), 6)


def citation_coverage(answer: str, citations: Sequence[str]) -> float:
    """引用覆盖：答案中出现的引用标识占给定引用集合的比例。

    教学代理：按引用标识字符串是否在答案文本中出现计算；真实侧按句子级
    论断绑定引用。
    """
    if not citations:
        return 0.0
    text = answer.lower()
    hit = sum(1 for cite in citations if str(cite).lower() in text)
    return round(hit / len(citations), 6)
