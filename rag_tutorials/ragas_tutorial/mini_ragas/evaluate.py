"""批量评测入口：``evaluate`` / ``aevaluate`` 与 EvaluationResult 装配。

真实源码锚点
------------
- 真实侧 ``src/ragas/evaluation.py``：``evaluate``（L349-L366）默认
  raise_exceptions=False / show_progress=True / batch_size=None /
  token_usage_parser=None；默认指标 4 个（L139-L144）；逐样本提交
  metric.single_turn_ascore / multi_turn_ascore（L243-L278）。

mini 简化点
-----------
- 指标可传实例或名字（名字经注册表装配）；judge / embedding 由入口统一注入；
  单 / 多轮指标按样本类型分流，不匹配的槽位记 NaN；未传 token_usage_parser
  时不记 token / 成本（P3-6）。
"""

from __future__ import annotations

import asyncio
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

from . import config
from .errors import ValidationError
from .executor import Executor, RunConfig
from .judge import HashEmbedding, ScriptedJudge, TokenUsage
from .metrics_base import Metric, MetricType
from .metrics_custom import AspectCritic, DiscreteMetric, RubricsScore
from .metrics_generation import (
    AnswerCorrectness,
    AnswerRelevancy,
    Faithfulness,
)
from .metrics_multiturn import (
    GoalAccuracy,
    TopicAdherence,
    ToolCallAccuracy,
    ToolCallF1,
)
from .metrics_retrieval import (
    ContextEntityRecall,
    ContextPrecision,
    ContextRecall,
    NoiseSensitivity,
)
from .result import EvaluationResult, MetricResult
from .schema import (
    EvaluationDataset,
    MultiTurnSample,
    Sample,
    SingleTurnSample,
)
from .utils import is_nan

#: 指标名 → 工厂（注入 judge / embeddings）。
MetricFactory = Callable[[Optional[ScriptedJudge], Optional[HashEmbedding]], Metric]

_METRIC_REGISTRY: Dict[str, MetricFactory] = {
    "answer_relevancy": lambda j, e: AnswerRelevancy(judge=j, embeddings=e),
    "context_precision": lambda j, e: ContextPrecision(judge=j),
    "faithfulness": lambda j, e: Faithfulness(),
    "context_recall": lambda j, e: ContextRecall(),
    "context_entity_recall": lambda j, e: ContextEntityRecall(),
    "noise_sensitivity": lambda j, e: NoiseSensitivity(judge=j),
    "answer_correctness": lambda j, e: AnswerCorrectness(embeddings=e),
    "discrete_metric": lambda j, e: DiscreteMetric(judge=j),
    "aspect_critic": lambda j, e: AspectCritic(definition="general", judge=j),
    "rubrics_score": lambda j, e: RubricsScore(judge=j),
    "topic_adherence": lambda j, e: TopicAdherence(),
    "tool_call_accuracy": lambda j, e: ToolCallAccuracy(),
    "tool_call_f1": lambda j, e: ToolCallF1(),
    "goal_accuracy": lambda j, e: GoalAccuracy(judge=j),
}


def resolve_metric(
    metric: Union[str, Metric],
    judge: Optional[ScriptedJudge],
    embeddings: Optional[HashEmbedding],
) -> Metric:
    """把指标名字符串 / 实例归一为指标实例。

    Args:
        metric: 指标名或 ``Metric`` 实例。
        judge: 脚本化判定器。
        embeddings: 嵌入器。

    Returns:
        指标实例；未知名字抛 ``ValidationError``。
    """
    if isinstance(metric, Metric):
        return metric
    if isinstance(metric, str):
        factory = _METRIC_REGISTRY.get(metric)
        if factory is None:
            raise ValidationError(f"unknown metric: {metric!r}")
        return factory(judge, embeddings)
    raise ValidationError(f"unsupported metric type: {type(metric).__name__}")


def _dataset_from(data: Union[EvaluationDataset, Sequence[Dict[str, Any]]]) -> EvaluationDataset:
    """把字典列表或数据集统一为 ``EvaluationDataset``。"""
    if isinstance(data, EvaluationDataset):
        return data
    return EvaluationDataset.from_list(list(data))


def _metric_applicable(metric: Metric, sample: Sample) -> bool:
    """指标轮次与样本类型是否匹配。"""
    if metric.metric_type == MetricType.SINGLE_TURN:
        return isinstance(sample, SingleTurnSample)
    return isinstance(sample, MultiTurnSample)


async def aevaluate(
    dataset: Union[EvaluationDataset, Sequence[Dict[str, Any]]],
    metrics: Optional[Sequence[Union[str, Metric]]] = None,
    judge: Optional[ScriptedJudge] = None,
    embeddings: Optional[HashEmbedding] = None,
    raise_exceptions: bool = False,
    show_progress: bool = True,
    batch_size: Optional[int] = None,
    column_map: Optional[Dict[str, str]] = None,
    token_usage_parser: Optional[Callable[[Any], TokenUsage]] = None,
    run_config: Optional[RunConfig] = None,
) -> EvaluationResult:
    """异步批量评测：装配指标、分流样本、执行打分并组装结果。

    Args:
        dataset: 评测数据集或字典列表。
        metrics: 指标列表（实例或名字）；缺省走 4 个默认指标。
        judge: 脚本化判定器。
        embeddings: 嵌入器。
        raise_exceptions: 单条失败是否上抛；默认 ``False``（失败记 NaN）。
        show_progress: 是否累计完成计数（mini 仅记账）。
        batch_size: 分批大小；``None`` 为单批全量并发。
        column_map: ``{标准列: 用户列名}`` 方向的列名映射。
        token_usage_parser: token 用量解析器；``None`` 时不记成本。
        run_config: 执行配置；缺省 ``RunConfig()``。

    Returns:
        ``EvaluationResult``。
    """
    data = _dataset_from(dataset)
    if column_map:
        data.remap_column_names(column_map)

    metric_specs = list(metrics or config.DEFAULT_METRICS)
    metric_instances = [resolve_metric(m, judge, embeddings) for m in metric_specs]

    # 列存在性校验（按指标必选列；只校验与指标轮次匹配的样本）。
    for metric in metric_instances:
        missing: List[str] = []
        for sample in data.samples:
            if not _metric_applicable(metric, sample):
                continue
            for column in metric.required_columns:
                if sample.get(column) is None and column not in missing:
                    missing.append(column)
        if missing:
            from .errors import MissingColumnError

            raise MissingColumnError(missing)

    executor = Executor(
        run_config=run_config,
        raise_exceptions=raise_exceptions,
        show_progress=show_progress,
        batch_size=batch_size,
    )

    scores: Dict[str, List[float]] = {
        metric.name: [float("nan")] * len(data) for metric in metric_instances
    }
    metric_results: Dict[str, List[MetricResult]] = {
        metric.name: [MetricResult(name=metric.name, score=float("nan"))] * len(data)
        for metric in metric_instances
    }
    binary_columns = [
        metric.name
        for metric in metric_instances
        if metric.output_type.value == "binary"
    ]

    plan: List[tuple[Metric, int]] = []
    jobs: List[Callable[[], MetricResult]] = []
    for metric in metric_instances:
        for index, sample in enumerate(data.samples):
            if not _metric_applicable(metric, sample):
                continue
            plan.append((metric, index))
            jobs.append(lambda m=metric, s=sample: m.score(s))

    raw_results = await executor.arun(jobs)

    for (metric, index), result in zip(plan, raw_results):
        if isinstance(result, MetricResult):
            scores[metric.name][index] = result.score
            metric_results[metric.name][index] = result
        else:
            scores[metric.name][index] = float("nan")

    cost: Optional[TokenUsage] = None
    if token_usage_parser is not None:
        cost = TokenUsage(0, 0, model="mini-scripted")

    return EvaluationResult(
        scores=scores,
        dataset=data,
        binary_columns=binary_columns,
        cost=cost,
        metric_results=metric_results,
    )


def evaluate(
    dataset: Union[EvaluationDataset, Sequence[Dict[str, Any]]],
    metrics: Optional[Sequence[Union[str, Metric]]] = None,
    judge: Optional[ScriptedJudge] = None,
    embeddings: Optional[HashEmbedding] = None,
    raise_exceptions: bool = False,
    show_progress: bool = True,
    batch_size: Optional[int] = None,
    column_map: Optional[Dict[str, str]] = None,
    token_usage_parser: Optional[Callable[[Any], TokenUsage]] = None,
    run_config: Optional[RunConfig] = None,
) -> EvaluationResult:
    """同步批量评测（``aevaluate`` 的事件循环包装，Jupyter 外使用）。"""
    return asyncio.run(
        aevaluate(
            dataset=dataset,
            metrics=metrics,
            judge=judge,
            embeddings=embeddings,
            raise_exceptions=raise_exceptions,
            show_progress=show_progress,
            batch_size=batch_size,
            column_map=column_map,
            token_usage_parser=token_usage_parser,
            run_config=run_config,
        )
    )
