"""检索侧指标：Context Precision / Recall / Entity Recall / Noise Sensitivity。

真实侧 ``_context_precision.py``、``_context_recall.py``、``_context_entities_recall.py``、
``_noise_sensitivity.py``：precision@k 平均、claim 支持率、实体集合交集、mode ∈
relevant/irrelevant（P2-5）。mini 为规则化近似，非真实 LLM 判定：相关性由 ScriptedJudge
脚本优先，脚本缺省时用 token 重合阈值近似；召回 / 实体比对为词面集合口径。
"""

from __future__ import annotations

from typing import List, Optional, Sequence

from . import config
from .errors import ValidationError
from .judge import ScriptedJudge
from .metrics_base import MetricOutputType, SingleTurnMetric
from .result import MetricResult
from .schema import Sample
from .utils import (
    entity_set,
    is_nan,
    mean,
    split_claims,
    token_overlap_ratio,
    tokenize,
)


def _relevance_flags(
    contexts: Sequence[str],
    reference_contexts: Optional[Sequence[str]],
    judge: Optional[ScriptedJudge],
    role: str,
    threshold: float,
) -> List[bool]:
    """标注每条上下文是否相关：judge 脚本优先，否则 token 重合近似。"""
    reference_tokens: set[str] = set()
    if reference_contexts:
        for ref in reference_contexts:
            reference_tokens.update(tokenize(ref))
    flags: List[bool] = []
    for index, context in enumerate(contexts):
        if judge is not None:
            verdict = judge.generate(role=role, key=str(index), prompt=context).strip().lower()
            if verdict in {"relevant", "true", "1", "yes"}:
                flags.append(True)
                continue
            if verdict in {"irrelevant", "false", "0", "no"}:
                flags.append(False)
                continue
        if reference_tokens:
            flags.append(token_overlap_ratio(tokenize(context), list(reference_tokens)) >= threshold)
        else:
            flags.append(bool(tokenize(context)))
    return flags


class ContextPrecision(SingleTurnMetric):
    """上下文精度：相关上下文排位靠前位置的 precision@k 平均（无相关上下文返回 NaN）。"""

    name = "context_precision"
    required_columns = ("retrieved_contexts",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, judge: Optional[ScriptedJudge] = None, threshold: float = config.DEFAULT_OVERLAP_THRESHOLD) -> None:
        self.judge = judge
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        contexts = list(sample.retrieved_contexts or [])
        flags = _relevance_flags(
            contexts, sample.reference_contexts, self.judge, "context_precision", self.threshold
        )
        precisions: List[float] = []
        relevant_so_far = 0
        for rank, relevant in enumerate(flags, start=1):
            if relevant:
                relevant_so_far += 1
                precisions.append(relevant_so_far / rank)
        score = mean(precisions)
        if is_nan(score):
            return MetricResult(name=self.name, score=score, reason="no relevant context")
        return MetricResult(
            name=self.name, score=round(score, 6),
            reason="average precision@k over relevant ranks", metadata={"flags": flags},
        )


class ContextRecall(SingleTurnMetric):
    """上下文召回：reference 拆为 claim，逐条看是否被任一检索上下文支持。"""

    name = "context_recall"
    required_columns = ("reference", "retrieved_contexts")
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, threshold: float = config.DEFAULT_OVERLAP_THRESHOLD) -> None:
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        claims = split_claims(sample.reference)
        context_tokens = [tokenize(ctx) for ctx in sample.retrieved_contexts or []]
        if not claims:
            return MetricResult(name=self.name, score=float("nan"), reason="reference has no claims")
        supported = 0
        for claim in claims:
            if any(token_overlap_ratio(tokenize(claim), c) >= self.threshold for c in context_tokens):
                supported += 1
        return MetricResult(
            name=self.name, score=round(supported / len(claims), 6),
            reason=f"{supported}/{len(claims)} claims supported",
            metadata={"supported": supported, "total": len(claims)},
        )


class ContextEntityRecall(SingleTurnMetric):
    """实体检索召回：retrieved 实体集合与 reference 实体集合的交集占比。

    真实侧为 LLM 依赖指标（P2-9）；mini 用词面实体集合近似。
    """

    name = "context_entity_recall"
    required_columns = ("reference", "retrieved_contexts")
    output_type = MetricOutputType.CONTINUOUS

    def _score(self, sample: Sample) -> MetricResult:
        reference_entities = entity_set(sample.reference)
        retrieved: set[str] = set()
        for context in sample.retrieved_contexts or []:
            retrieved.update(entity_set(context))
        if not reference_entities:
            return MetricResult(name=self.name, score=float("nan"), reason="reference has no entities")
        overlap = reference_entities & retrieved
        return MetricResult(
            name=self.name, score=round(len(overlap) / len(reference_entities), 6),
            reason=f"{len(overlap)}/{len(reference_entities)} entities recalled",
            metadata={"overlap": sorted(overlap), "reference": sorted(reference_entities)},
        )


class NoiseSensitivity(SingleTurnMetric):
    """噪声敏感度：检索排位对噪声 / 相关上下文的敏感程度（mode ∈ relevant/irrelevant）。

    mode 默认 ``"relevant"``（P2-5）；irrelevant 统计噪声上下文出现在上半区比例。
    """

    name = "noise_sensitivity"
    required_columns = ("retrieved_contexts",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(
        self,
        mode: str = "relevant",
        judge: Optional[ScriptedJudge] = None,
        threshold: float = config.DEFAULT_OVERLAP_THRESHOLD,
    ) -> None:
        if mode not in {"relevant", "irrelevant"}:
            raise ValidationError(f"invalid NoiseSensitivity mode: {mode!r} (relevant/irrelevant)")
        self.mode = mode
        self.judge = judge
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        contexts = list(sample.retrieved_contexts or [])
        flags = _relevance_flags(
            contexts, sample.reference_contexts, self.judge, "noise_sensitivity", self.threshold
        )
        if not contexts:
            return MetricResult(name=self.name, score=float("nan"), reason="no contexts")
        if self.mode == "relevant":
            positions = [i + 1 for i, f in enumerate(flags) if f]
            if not positions:
                return MetricResult(name=self.name, score=float("nan"), reason="no relevant context")
            score = mean(pos / len(contexts) for pos in positions)
            reason = "mean relative rank of relevant contexts"
        else:
            half = max(1, len(contexts) // 2)
            noise_top = sum(1 for i, f in enumerate(flags) if not f and i < half)
            noise_total = sum(1 for f in flags if not f)
            score = noise_top / noise_total if noise_total else 0.0
            reason = "fraction of noise contexts in top half"
        if is_nan(score):
            return MetricResult(name=self.name, score=score, reason=reason)
        return MetricResult(
            name=self.name, score=round(score, 6), reason=reason,
            metadata={"flags": flags, "mode": self.mode},
        )
