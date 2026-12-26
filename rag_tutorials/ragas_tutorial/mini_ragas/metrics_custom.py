"""自定义指标：离散档指标、方面评审与打分细则（rubrics）。

真实源码锚点
------------
- 真实侧 ``src/ragas/metrics/_discrete.py``（``DiscreteMetric``，allowed_values
  默认 ``["pass", "fail"]``，P2-10）、``_aspect_critic.py``（``AspectCritic``，
  strictness=1）、``_rubrics_score.py``（rubric 键分档）。

mini 简化点（规则化近似，非真实 LLM 判定）
------------------------------------------
- 档位判定由 ``ScriptedJudge`` 脚本优先，缺省时读样本回答文本归一化；
  离散指标输出 0/1 分数与档位标签并存；rubric 匹配按键名字面命中。
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence, Tuple

from .errors import ValidationError
from .judge import ScriptedJudge
from .metrics_base import MetricOutputType, SingleTurnMetric
from .result import MetricResult
from .schema import Sample


class DiscreteMetric(SingleTurnMetric):
    """离散档指标：输出限定在 ``allowed_values`` 取值域内。

    Args:
        allowed_values: 合法档位，默认 ``("pass", "fail")``；第一档记 1.0，
            其余记 0.0。
        judge: 脚本化判定器。
        column: 缺省判定时读取的样本列名。
    """

    name = "discrete_metric"
    required_columns = ("response",)
    output_type = MetricOutputType.DISCRETE

    def __init__(
        self,
        allowed_values: Sequence[str] = ("pass", "fail"),
        judge: Optional[ScriptedJudge] = None,
        column: str = "response",
    ) -> None:
        if not allowed_values:
            raise ValidationError("allowed_values must not be empty")
        self.allowed_values: Tuple[str, ...] = tuple(str(v) for v in allowed_values)
        self.judge = judge
        self.column = column

    def _verdict(self, sample: Sample) -> str:
        if self.judge is not None:
            return self.judge.generate(role="discrete", key=self.name, prompt=sample.response or "")
        raw = sample.get(self.column)
        return str(raw or "").strip().lower()

    def _score(self, sample: Sample) -> MetricResult:
        verdict = self._verdict(sample).lower()
        if verdict not in self.allowed_values:
            # 未命中合法档位：归到最后一档（mini 容错口径，理由注明）。
            verdict = self.allowed_values[-1]
        score = 1.0 if verdict == self.allowed_values[0] else 0.0
        return MetricResult(
            name=self.name,
            score=score,
            reason=f"verdict={verdict!r}",
            metadata={"verdict": verdict, "allowed_values": list(self.allowed_values)},
        )


class AspectCritic(SingleTurnMetric):
    """方面评审：按定义的方面（definition）给出二值评判。

    Args:
        definition: 评审方面描述（如「事实一致性」「语气得体」）。
        strictness: 自一致性重复次数，默认 1（真实侧口径，不是 3）。
        judge: 脚本化判定器。
    """

    name = "aspect_critic"
    required_columns = ("response",)
    output_type = MetricOutputType.BINARY

    def __init__(
        self,
        definition: str,
        strictness: int = 1,
        judge: Optional[ScriptedJudge] = None,
    ) -> None:
        if strictness <= 0:
            raise ValidationError("strictness must be positive")
        self.definition = definition
        self.strictness = strictness
        self.judge = judge

    def _score(self, sample: Sample) -> MetricResult:
        verdicts = []
        for index in range(self.strictness):
            if self.judge is not None:
                verdicts.append(
                    self.judge.generate(
                        role="aspect_critic",
                        key=f"{self.name}-{index}",
                        prompt=sample.response or "",
                    ).strip().lower()
                )
            else:
                verdicts.append("good" if sample.response else "bad")
        positive = {"good", "pass", "true", "1", "yes", "1.0"}
        score = 1.0 if any(v in positive for v in verdicts) else 0.0
        return MetricResult(
            name=self.name,
            score=score,
            reason=f"aspect={self.definition!r}, verdicts={verdicts}",
            metadata={"definition": self.definition, "verdicts": verdicts},
        )


class RubricsScore(SingleTurnMetric):
    """打分细则指标：按 rubric 键分档匹配样本回答。

    Args:
        rubric: ``{档位名: 档位说明}``，例如 ``{"good": "...", "bad": "..."}``。
        judge: 脚本化判定器。
    """

    name = "rubrics_score"
    required_columns = ("response", "rubrics")
    output_type = MetricOutputType.DISCRETE

    def __init__(
        self,
        rubric: Optional[Dict[str, str]] = None,
        judge: Optional[ScriptedJudge] = None,
    ) -> None:
        self.rubric: Dict[str, str] = dict(rubric or {})
        self.judge = judge

    def _score(self, sample: Sample) -> MetricResult:
        rubrics = sample.rubrics if sample.rubrics is not None else self.rubric
        levels = list(rubrics.keys()) if rubrics else ["unspecified"]
        if self.judge is not None:
            verdict = self.judge.generate(
                role="rubrics", key=self.name, prompt=sample.response or ""
            ).strip().lower()
        else:
            verdict = levels[0]
        if verdict not in levels:
            verdict = levels[-1]
        score = 1.0 if verdict == levels[0] else 0.0
        return MetricResult(
            name=self.name,
            score=score,
            reason=f"rubric level={verdict!r}",
            metadata={"level": verdict, "levels": levels},
        )
