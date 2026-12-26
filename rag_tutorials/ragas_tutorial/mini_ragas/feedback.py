"""生产反馈闭环（教学补充）：bad case 挖掘 → 回写数据集 → 回归。

真实源码锚点
------------
- 真实侧只提供数据集存取与 ``required_columns`` 契约，不内置 bad case 挖掘
  与回写流程（P3-10）；本模块是教程第 23 章反馈闭环的 mini 镜像。

mini 简化点
-----------
- 失败判定为分数低于阈值；bad case 样本按原字段深拷贝为新样本，可追加进
  ``EvaluationDataset`` 进入下一轮评测；多轮样本保留消息序列与参考字段。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Optional

from .errors import ValidationError
from .result import EvaluationResult
from .schema import (
    EvaluationDataset,
    Message,
    MultiTurnSample,
    Sample,
    SingleTurnSample,
    _message_from_dict,
)
from .utils import is_nan


def bad_cases(
    result: EvaluationResult,
    metric: str,
    threshold: float,
) -> List[Dict[str, Any]]:
    """挖掘指定指标下分数低于阈值的 bad case。

    Args:
        result: 评测结果。
        metric: 指标名。
        threshold: 失败阈值。

    Returns:
        ``[{index, score, reason}, ...]``，按样本序号升序。
    """
    if metric not in result.scores:
        raise ValidationError(f"metric not present in result: {metric!r}")
    scores = result.scores[metric]
    reasons = _reasons(result, metric)
    cases: List[Dict[str, Any]] = []
    for index, score in enumerate(scores):
        if score is None or is_nan(score):
            continue
        if score < threshold:
            cases.append(
                {
                    "index": index,
                    "score": score,
                    "reason": reasons[index] if index < len(reasons) else "",
                }
            )
    return cases


def _reasons(result: EvaluationResult, metric: str) -> List[str]:
    container = getattr(result, "metric_results", None) or {}
    results = container.get(metric, [])
    return [getattr(r, "reason", "") for r in results]


def _clone_sample(sample: Sample) -> Sample:
    """深拷贝样本为新实例（字段不与原样本共享可变对象）。"""
    if isinstance(sample, SingleTurnSample):
        return SingleTurnSample(**deepcopy(sample.to_dict()))
    if isinstance(sample, MultiTurnSample):
        messages = [_message_from_dict(m.to_dict()) for m in sample.user_input]
        payload = deepcopy(sample.to_dict())
        payload.pop("user_input")
        return MultiTurnSample(user_input=messages, **payload)
    raise ValidationError(f"unsupported sample type: {type(sample).__name__}")


def bad_cases_to_samples(
    result: EvaluationResult,
    dataset: EvaluationDataset,
    metric: str,
    threshold: float,
) -> List[Sample]:
    """把 bad case 还原为新样本列表（深拷贝，可安全追加进数据集）。

    Args:
        result: 评测结果。
        dataset: 与结果对齐的数据集。
        metric: 指标名。
        threshold: 失败阈值。

    Returns:
        新样本列表。
    """
    cases = bad_cases(result, metric, threshold)
    samples: List[Sample] = []
    for case in cases:
        index = case["index"]
        samples.append(_clone_sample(dataset.samples[index]))
    return samples


def append_to_dataset(dataset: EvaluationDataset, samples: List[Sample]) -> int:
    """把样本追加进数据集，返回追加条数。

    Args:
        dataset: 目标数据集。
        samples: 待追加样本。

    Returns:
        追加条数。
    """
    count = 0
    for sample in samples:
        dataset.append(sample)
        count += 1
    return count
