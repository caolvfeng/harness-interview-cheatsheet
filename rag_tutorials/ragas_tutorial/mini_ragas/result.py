"""结果模型：单条指标结果、数据集级聚合与 EvaluationResult 装配。

真实源码锚点
------------
- 真实侧 ``src/ragas/metrics/result.py``：``MetricResult``（value / reason /
  traces）；``src/ragas/dataset_schema.py#L411-L434``：``EvaluationResult``
  字段 scores / dataset / binary_columns / cost_cb / traces / ragas_traces /
  run_id；``total_tokens()`` 在无 cost_cb 时抛 ValueError（L498-L519）。

mini 简化点
-----------
- mini 不持 traces / ragas_traces；成本只记一条 ``TokenUsage``；聚合时 NaN
  按真实侧口径过滤（失败行不参与均值），无有效样本返回 NaN。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from .errors import RagasError, ValidationError
from .judge import TokenUsage
from .schema import EvaluationDataset, Sample
from .utils import is_nan, mean


@dataclass
class MetricResult:
    """单条样本在单个指标上的判定结果。

    Attributes:
        name: 指标名（snake_case，与 ``Metric.name`` 一致）。
        score: 分数；失败行为 ``float('nan')``。
        reason: 判定理由（mini 规则化说明文本）。
        tokens_out: 该条判定消耗的输出 token（记账口径，无 parser 时为 0）。
        metadata: 附加结构化信息（claim 命中、证据片段等）。
    """

    name: str
    score: float
    reason: str = ""
    tokens_out: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（快照 / 报告用）。"""
        return {
            "name": self.name,
            "score": self.score,
            "reason": self.reason,
            "tokens_out": self.tokens_out,
            "metadata": self.metadata,
        }


@dataclass
class EvaluationResult:
    """一次 ``evaluate()`` 的数据集级结果。

    Attributes:
        scores: ``{指标名: [每条得分, ...]}``，顺序与 ``dataset.samples`` 对齐。
        dataset: 被评测数据集（原样回填）。
        binary_columns: 输出类型为 binary 的指标名列表。
        run_id: 本次评测运行 id（确定性口径下用 uuid 16 进制；demo 可覆盖）。
        cost: 累计 token 用量；``token_usage_parser=None`` 时为 ``None``。
    """

    scores: Dict[str, List[float]]
    dataset: Optional[EvaluationDataset] = None
    binary_columns: List[str] = field(default_factory=list)
    run_id: str = ""
    cost: Optional[TokenUsage] = None
    metric_results: Optional[Dict[str, List[MetricResult]]] = None

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = uuid.uuid4().hex[:12]

    # -- 聚合 ----------------------------------------------------------------

    def aggregate(self) -> Dict[str, float]:
        """逐指标求均值（NaN 过滤；无有效样本返回 NaN）。

        Returns:
            ``{指标名: 均值}``。
        """
        return {name: mean(scores) for name, scores in self.scores.items()}

    def per_sample(self, index: int) -> Dict[str, float]:
        """取第 ``index`` 条样本在各指标上的得分。"""
        return {
            name: scores[index] for name, scores in self.scores.items()
        }

    # -- 成本 / token ---------------------------------------------------------

    def total_tokens(self) -> int:
        """累计 token 数；未提供 cost（无 token_usage_parser）时抛 ``RagasError``。

        真实侧 ``dataset_schema.py#L498-L519``：cost_cb 为 None 时
        ``total_tokens()`` 抛 ValueError，提示需传 ``token_usage_parser``。
        """
        if self.cost is None:
            raise RagasError(
                "token usage is not recorded: pass token_usage_parser to "
                "evaluate() before calling total_tokens()"
            )
        return self.cost.total_tokens

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（报告 / 快照用）。"""
        return {
            "run_id": self.run_id,
            "scores": self.scores,
            "binary_columns": list(self.binary_columns),
            "aggregate": self.aggregate(),
            "cost": self.cost.to_dict() if self.cost is not None else None,
        }


def process(
    metric_results: Sequence[Sequence[MetricResult]],
    dataset: Optional[EvaluationDataset] = None,
    binary_columns: Optional[Sequence[str]] = None,
    cost: Optional[TokenUsage] = None,
) -> EvaluationResult:
    """把逐指标的 ``MetricResult`` 列表装配为 ``EvaluationResult``。

    Args:
        metric_results: 外层按指标、内层按样本顺序的结果序列。
        dataset: 回填的评测数据集。
        binary_columns: binary 输出类型的指标名。
        cost: 累计 token 用量。

    Returns:
        装配好的 ``EvaluationResult``。
    """
    scores: Dict[str, List[float]] = {}
    for results in metric_results:
        if not results:
            continue
        name = results[0].name
        scores[name] = [r.score for r in results]
    return EvaluationResult(
        scores=scores,
        dataset=dataset,
        binary_columns=list(binary_columns or []),
        cost=cost,
    )


def aggregate(scores: Sequence[float]) -> float:
    """单指标序列均值（NaN 过滤；空序列返回 NaN）。"""
    return mean(scores)


def filter_valid(scores: Sequence[float]) -> List[float]:
    """过滤 NaN 与 None，返回有效分数列表。"""
    return [s for s in scores if s is not None and not is_nan(s)]
