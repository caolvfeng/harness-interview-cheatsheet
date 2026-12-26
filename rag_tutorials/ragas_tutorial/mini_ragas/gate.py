"""CI 回归门禁（教学补充）：基线对比与阈值判定。

真实源码锚点
------------
- 真实仓库**没有内置阈值门禁**：``validation.py`` 只做列与类型校验，CLI
  ``evals --baseline`` 仅展示 baseline / delta（P3-10）。本模块是教程第 22 章
 在外部 CI 层自建门禁的 mini 镜像，正文须明确标注这一点。

mini 简化点
-----------
- 基线 / 当前结果均为逐指标均值字典；``thresholds`` 是允许的最小 delta
  （如 ``{"faithfulness": -0.05}`` 允许相对基线最多回落 0.05）；delta 低于
  阈值即判失败。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Union

from .errors import GateError
from .result import EvaluationResult
from .utils import is_nan

#: 门禁默认阈值（教学示例口径，非真实仓库默认值）。
DEFAULT_THRESHOLDS: Dict[str, float] = {"faithfulness": -0.05}


@dataclass
class Baseline:
    """评测基线：指标均值快照。

    Attributes:
        name: 基线名称（如 ``"release-v1"``）。
        scores: ``{指标名: 基线均值}``。
    """

    name: str
    scores: Dict[str, float]


@dataclass
class ComparisonResult:
    """两次评测的逐指标对比结果。

    Attributes:
        baseline: 基线均值。
        current: 当前均值。
        deltas: ``{指标名: 当前 - 基线}``。
    """

    baseline: Dict[str, float]
    current: Dict[str, float]
    deltas: Dict[str, float] = field(default_factory=dict)


@dataclass
class GateReport:
    """门禁判定报告。

    Attributes:
        passed: 是否全部通过。
        failures: 失败项列表 ``{metric, baseline, current, delta, threshold}``。
    """

    passed: bool
    failures: List[Dict[str, Any]] = field(default_factory=list)


def _as_aggregate(current: Union[EvaluationResult, Dict[str, float]]) -> Dict[str, float]:
    """把 EvaluationResult 或均值字典统一为均值字典。"""
    if isinstance(current, EvaluationResult):
        return current.aggregate()
    return dict(current)


def compare_runs(
    baseline: Baseline,
    current: Union[EvaluationResult, Dict[str, float]],
) -> ComparisonResult:
    """对比基线与当前评测，计算逐指标 delta。

    Args:
        baseline: 基线快照。
        current: 当前评测结果或均值字典。

    Returns:
        ``ComparisonResult``；基线或当前缺失 / NaN 的指标 delta 记 NaN。
    """
    current_scores = _as_aggregate(current)
    deltas: Dict[str, float] = {}
    for metric in sorted(set(baseline.scores) | set(current_scores)):
        base = baseline.scores.get(metric)
        cur = current_scores.get(metric)
        if base is None or is_nan(base) or cur is None or is_nan(cur):
            deltas[metric] = float("nan")
        else:
            deltas[metric] = round(cur - base, 6)
    return ComparisonResult(
        baseline=dict(baseline.scores),
        current=current_scores,
        deltas=deltas,
    )


def check_gate(
    comparison: ComparisonResult,
    thresholds: Optional[Dict[str, float]] = None,
) -> GateReport:
    """按阈值判定门禁是否通过。

    Args:
        comparison: 对比结果。
        thresholds: ``{指标名: 允许最小 delta}``；缺省 ``DEFAULT_THRESHOLDS``。

    Returns:
        ``GateReport``；任一受检指标 delta 低于阈值即 ``passed=False``。

    Raises:
        GateError: 阈值中的指标在对比结果中不存在。
    """
    rules = dict(thresholds if thresholds is not None else DEFAULT_THRESHOLDS)
    failures: List[Dict[str, Any]] = []
    for metric, threshold in rules.items():
        if metric not in comparison.deltas:
            raise GateError(f"metric not present in comparison: {metric!r}")
        delta = comparison.deltas[metric]
        if is_nan(delta):
            failures.append(
                {
                    "metric": metric,
                    "baseline": comparison.baseline.get(metric),
                    "current": comparison.current.get(metric),
                    "delta": float("nan"),
                    "threshold": threshold,
                    "reason": "score is NaN",
                }
            )
            continue
        if delta < threshold:
            failures.append(
                {
                    "metric": metric,
                    "baseline": comparison.baseline.get(metric),
                    "current": comparison.current.get(metric),
                    "delta": delta,
                    "threshold": threshold,
                    "reason": f"delta {delta} below threshold {threshold}",
                }
            )
    return GateReport(passed=not failures, failures=failures)
