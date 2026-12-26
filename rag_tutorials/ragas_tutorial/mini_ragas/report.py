"""结果报告：切片聚合、失败聚类与 Markdown 表格输出。

真实源码锚点
------------
- 真实侧结果分析在 ``src/ragas/experiment.py`` 与 CLI 表格输出；仓库本身不做
  失败聚类门禁（P3-10）。本模块为教程第 21 章的观测辅助。

mini 简化点
-----------
- 切片键由调用方函数给出；失败聚类按 reason 首段前缀归并；Markdown 为
  纯文本表格字符串，不含样式与外部依赖。
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Sequence

from .result import EvaluationResult, MetricResult, filter_valid
from .schema import Sample
from .utils import mean


def slice_scores(
    result: EvaluationResult,
    key_fn: Callable[[Sample, int], Any],
) -> Dict[Any, Dict[str, float]]:
    """按样本切片聚合：每个切片内逐指标求均值（NaN 过滤）。

    Args:
        result: 评测结果。
        key_fn: ``(sample, index) → 切片键``，例如按 persona_name / 难度分组。

    Returns:
        ``{切片键: {指标名: 均值}}``。
    """
    if result.dataset is None:
        return {}
    groups: Dict[Any, List[int]] = defaultdict(list)
    for index, sample in enumerate(result.dataset.samples):
        groups[key_fn(sample, index)].append(index)

    report: Dict[Any, Dict[str, float]] = {}
    for key, indices in groups.items():
        slice_report: Dict[str, float] = {}
        for metric, scores in result.scores.items():
            slice_report[metric] = mean([scores[i] for i in indices])
        report[key] = slice_report
    return report


def cluster_failures(
    result: EvaluationResult,
    metric: str,
    threshold: float,
) -> Dict[str, List[Dict[str, Any]]]:
    """按 reason 前缀聚类失败样本（分数低于阈值即失败）。

    Args:
        result: 评测结果。
        metric: 指标名。
        threshold: 失败阈值；分数低于该值进入失败聚类。

    Returns:
        ``{reason 前缀: [{index, score, reason}, ...]}``；无理由时前缀记
        ``"unknown"``。
    """
    scores = result.scores.get(metric, [])
    reasons = _reasons(result, metric)
    clusters: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for index, score in enumerate(scores):
        if score is not None and not is_nan_score(score) and score < threshold:
            reason = reasons[index] if index < len(reasons) else "unknown"
            prefix = reason.split(":", 1)[0].strip() or "unknown"
            clusters[prefix].append(
                {"index": index, "score": score, "reason": reason}
            )
    return dict(clusters)


def _reasons(result: EvaluationResult, metric: str) -> List[str]:
    """从保留的 MetricResult 中取理由列表；未保留时返回空串列表。"""
    container = getattr(result, "metric_results", None) or {}
    results = container.get(metric, [])
    return [r.reason if isinstance(r, MetricResult) else "" for r in results]


def is_nan_score(value: float) -> bool:
    """局部 NaN 判断（避免重复导入 utils.is_nan 的调用面）。"""
    from .utils import is_nan

    return is_nan(value)


def to_markdown(result: EvaluationResult) -> str:
    """把评测结果渲染为 Markdown 文本（聚合表 + 逐样本表）。

    Args:
        result: 评测结果。

    Returns:
        Markdown 字符串；无数据时返回空表占位。
    """
    lines: List[str] = []
    aggregate = result.aggregate()

    lines.append("## 指标聚合")
    lines.append("")
    lines.append("| 指标 | 均值 | 有效样本数 |")
    lines.append("| --- | --- | --- |")
    for metric, score in aggregate.items():
        valid = len(filter_valid(result.scores.get(metric, [])))
        score_text = "nan" if is_nan_score(score) else f"{score:.6f}"
        lines.append(f"| {metric} | {score_text} | {valid} |")

    if result.dataset is not None:
        lines.append("")
        lines.append("## 逐样本得分")
        lines.append("")
        header = ["#"] + list(result.scores.keys())
        lines.append("| " + " | ".join(header) + " |")
        lines.append("| " + " | ".join(["---"] * len(header)) + " |")
        n_rows = min(
            len(result.dataset),
            *(len(scores) for scores in result.scores.values()),
        ) if result.scores else len(result.dataset)
        for index in range(n_rows):
            row = [str(index)]
            for metric in result.scores:
                value = result.scores[metric][index]
                row.append("nan" if is_nan_score(value) else f"{value:.6f}")
            lines.append("| " + " | ".join(row) + " |")

    lines.append("")
    lines.append(f"run_id: `{result.run_id}`")
    return "\n".join(lines)
