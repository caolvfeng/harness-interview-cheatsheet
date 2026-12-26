"""多轮与 Agent 指标：主题贴合、工具调用准确性 / F1 与目标达成。

真实源码锚点
------------
- 真实侧 ``src/ragas/metrics/_topic_adherence.py``（mode ∈ precision/recall/f1，
  默认 f1，P2-6）、``_tool_call_accuracy.py``（strict_order=True，P2-7）、
  ``_tool_call_f1.py``（集合交集 / 差集）、``_goal_accuracy.py``。

mini 简化点（规则化近似，非真实 LLM 判定）
------------------------------------------
- 主题比对按词面集合；工具调用比对按 ``name + args`` 归一化元组；目标达成
  由脚本判定或 token 重合近似。多轮指标只适配 ``MultiTurnSample``。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from .errors import ValidationError
from .judge import ScriptedJudge
from .metrics_base import MetricOutputType, MultiTurnMetric
from .result import MetricResult
from .schema import MultiTurnSample
from .utils import f1_score, token_overlap_ratio, tokenize


def _normalize_call(call: Dict[str, Any]) -> Tuple[str, Tuple[Tuple[str, str], ...]]:
    """把工具调用归一化为 ``(name, sorted(args 元组))``，便于相等比较。"""
    name = str(call.get("name", "")).strip()
    args = call.get("args") or {}
    args_tuple = tuple(sorted((str(k), str(v)) for k, v in dict(args).items()))
    return name, args_tuple


class TopicAdherence(MultiTurnMetric):
    """主题贴合：实际回答主题与参考主题的 precision / recall / f1。

    Args:
        mode: ``"precision"`` / ``"recall"`` / ``"f1"``，默认 ``"f1"``；
            本版本无 valid/partial/irrelevant 三档（P2-6）。
    """

    name = "topic_adherence"
    required_columns = ("reference_topics",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, mode: str = "f1") -> None:
        if mode not in {"precision", "recall", "f1"}:
            raise ValidationError(
                f"invalid TopicAdherence mode: {mode!r} "
                "(precision/recall/f1)"
            )
        self.mode = mode

    def _actual_topics(self, sample: MultiTurnSample) -> set[str]:
        """从最后一条 AIMessage 抽取实际主题 token 集合。"""
        content = sample.response
        return set(tokenize(content))

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        reference = set(sample.reference_topics or [])
        actual = self._actual_topics(sample)
        if not reference:
            return MetricResult(
                name=self.name, score=float("nan"), reason="reference topics empty"
            )
        intersection = reference & actual
        precision = len(intersection) / len(actual) if actual else 0.0
        recall = len(intersection) / len(reference)
        if self.mode == "precision":
            score = precision
        elif self.mode == "recall":
            score = recall
        else:
            if precision + recall == 0.0:
                score = 0.0
            else:
                score = 2 * precision * recall / (precision + recall)
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"mode={self.mode}, intersection={len(intersection)}",
            metadata={
                "reference": sorted(reference),
                "actual": sorted(actual),
                "precision": round(precision, 6),
                "recall": round(recall, 6),
            },
        )


class ToolCallAccuracy(MultiTurnMetric):
    """工具调用准确性：实际调用与参考调用的对齐程度。

    Args:
        strict_order: 是否严格按顺序匹配，默认 ``True``（真实侧口径）；
            ``False`` 时先按 name 排序再对齐。
    """

    name = "tool_call_accuracy"
    required_columns = ("reference_tool_calls",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, strict_order: bool = True) -> None:
        self.strict_order = strict_order

    def _align(self, actual: List[Dict[str, Any]], reference: List[Dict[str, Any]]):
        actual_norm = [_normalize_call(c) for c in actual]
        reference_norm = [_normalize_call(c) for c in reference]
        if not self.strict_order:
            actual_norm.sort()
            reference_norm.sort()
        return actual_norm, reference_norm

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        actual = sample.tool_calls
        reference = sample.reference_tool_calls or []
        actual_norm, reference_norm = self._align(actual, reference)
        if not reference_norm:
            return MetricResult(
                name=self.name, score=float("nan"), reason="reference tool calls empty"
            )
        matches = 0
        for index in range(min(len(actual_norm), len(reference_norm))):
            if actual_norm[index] == reference_norm[index]:
                matches += 1
        score = matches / len(reference_norm)
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"{matches}/{len(reference_norm)} calls aligned",
            metadata={
                "matches": matches,
                "reference": len(reference_norm),
                "strict_order": self.strict_order,
            },
        )


class ToolCallF1(MultiTurnMetric):
    """工具调用 F1：按 name+args 集合交集 / 差集计算（无序匹配）。"""

    name = "tool_call_f1"
    required_columns = ("reference_tool_calls",)
    output_type = MetricOutputType.CONTINUOUS

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        actual = {_normalize_call(c) for c in sample.tool_calls}
        reference = {_normalize_call(c) for c in sample.reference_tool_calls or []}
        if not reference:
            return MetricResult(
                name=self.name, score=float("nan"), reason="reference tool calls empty"
            )
        tp = len(actual & reference)
        fp = len(actual - reference)
        fn = len(reference - actual)
        score = f1_score(tp, fp, fn)
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"tp={tp}, fp={fp}, fn={fn}",
            metadata={"tp": tp, "fp": fp, "fn": fn},
        )


class GoalAccuracy(MultiTurnMetric):
    """目标达成：多轮任务最终回答是否达成参考目标（二值）。

    Args:
        judge: 脚本化判定器；缺省时用回答与目标的 token 重合近似。
        threshold: 重合阈值，缺省走配置默认值。
    """

    name = "goal_accuracy"
    required_columns = ("reference",)
    output_type = MetricOutputType.BINARY

    def __init__(
        self,
        judge: Optional[ScriptedJudge] = None,
        threshold: Optional[float] = None,
    ) -> None:
        self.judge = judge
        self.threshold = threshold

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        goal = sample.reference or ""
        response = sample.response
        if self.judge is not None:
            verdict = self.judge.generate(
                role="goal_accuracy", key="goal", prompt=response
            ).strip().lower()
            score = 1.0 if verdict in {"yes", "pass", "true", "1", "1.0"} else 0.0
            reason = f"judge verdict={verdict!r}"
        else:
            overlap = token_overlap_ratio(tokenize(goal), tokenize(response))
            threshold = self.threshold if self.threshold is not None else 0.5
            score = 1.0 if overlap >= threshold else 0.0
            reason = f"token overlap={round(overlap, 6)}"
        return MetricResult(
            name=self.name,
            score=score,
            reason=reason,
            metadata={"goal": goal, "response": response},
        )
