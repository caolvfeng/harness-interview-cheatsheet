# -*- coding: utf-8 -*-
"""demo_17_custom_metrics —— 第 17 章：自定义指标（离散档 / 方面评审 / 打分细则 / 自定义单轮指标）。

展示什么
--------
1. ``DiscreteMetric``：默认取值域 ``("pass", "fail")``，打印 pass / fail 两种判定的
   ``MetricResult``，并演示空取值域触发的 ``ValidationError`` 与 ``output_type``；
2. ``AspectCritic``：按 ``definition`` 构造，脚本化 judge 跑两条样本，打印 score / reason；
3. ``RubricsScore``：带 ``{"5": "完全正确", "1": "完全错误"}`` 分档细则样本；
4. 自定义 ``SingleTurnMetric`` 子类 ``KeyTermCoverage``（回答覆盖查询关键实体的比例），
   走 ``evaluate(ds, metrics=[KeyTermCoverage()])`` 并打印 ``aggregate()``。

对应讲义：第 17 章 §三 离散档指标 / §四 方面评审 / §五 打分细则 / §六 自定义指标接口。
真实锚点：``src/ragas/metrics/_discrete.py``、``_aspect_critic.py``、``_rubrics_score.py``；
mini 为规则化近似，非真实 LLM 判定；真实 ragas v0.4.4 只读未安装未运行。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import kv, make_dataset, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    AspectCritic,
    DiscreteMetric,
    MetricResult,
    RubricsScore,
    ScriptedJudge,
    SingleTurnMetric,
    SingleTurnSample,
    ValidationError,
    evaluate,
)


def _sample(response: str, rubrics=None) -> SingleTurnSample:
    return SingleTurnSample(
        user_input="冷藏车厢的温控范围是多少？",
        retrieved_contexts=["冷藏车厢的温控范围为二到八摄氏度。"],
        response=response,
        rubrics=rubrics,
    )


class KeyTermCoverage(SingleTurnMetric):
    """自定义单轮指标：回答覆盖查询关键实体（实体集合）的比例。

    自定义指标只需声明 ``name`` / ``required_columns`` / 覆写 ``_score``，
    基类 ``Metric.score`` 负责类型校验与必选列校验。
    """

    name = "key_term_coverage"
    required_columns = ("user_input", "response")

    def _score(self, sample: SingleTurnSample) -> MetricResult:
        from mini_ragas.utils import entity_set, tokenize

        key_terms = entity_set(sample.user_input)
        response_tokens = set(tokenize(sample.response or ""))
        covered = sorted(key_terms & response_tokens)
        coverage = len(covered) / len(key_terms) if key_terms else 0.0
        return MetricResult(
            name=self.name,
            score=round(coverage, 6),
            reason=f"covered={covered} of {sorted(key_terms)}",
            metadata={"covered": covered, "total": len(key_terms)},
        )


def main() -> None:
    print("demo_17_custom_metrics — 自定义指标：离散档 / 方面评审 / 打分细则 / 自定义单轮指标")

    print(section("1. DiscreteMetric：默认取值域与两种判定"))
    discrete = DiscreteMetric()
    print(kv("allowed_values", list(discrete.allowed_values)))
    print(kv("output_type", discrete.output_type.value))
    judge = ScriptedJudge({"discrete_metric": ["pass", "fail"]})
    pass_result = DiscreteMetric(judge=judge).score(_sample("pass"))
    fail_result = DiscreteMetric(judge=judge).score(_sample("fail"))
    print(kv("verdict_pass", {"score": pass_result.score, "reason": pass_result.reason,
                              "metadata": pass_result.metadata}))
    print(kv("verdict_fail", {"score": fail_result.score, "reason": fail_result.reason,
                               "metadata": fail_result.metadata}))
    try:
        DiscreteMetric(allowed_values=[])
    except ValidationError as exc:
        print(kv("empty_allowed_values_error", f"{type(exc).__name__}: {exc}"))

    print(section("2. AspectCritic：方面二值评审"))
    critic = AspectCritic(
        definition="事实一致性",
        judge=ScriptedJudge({"aspect_critic": ["pass", "fail"]}),
    )
    good = critic.score(_sample("冷藏车厢的温控范围为二到八摄氏度。"))
    bad = critic.score(_sample("冷藏车厢每月消毒一次。"))
    print(kv("aspect_good", {"score": good.score, "reason": good.reason}))
    print(kv("aspect_bad", {"score": bad.score, "reason": bad.reason}))

    print(section("3. RubricsScore：按细则分档匹配"))
    rubrics = {"5": "完全正确", "1": "完全错误"}
    rubric_metric = RubricsScore(rubric=rubrics)
    rubric_sample = _sample("冷藏车厢的温控范围为二到八摄氏度。", rubrics=rubrics)
    rubric_result = rubric_metric.score(rubric_sample)
    print(kv("rubric_level", {"score": rubric_result.score, "reason": rubric_result.reason,
                               "metadata": rubric_result.metadata}))

    print(section("4. 自定义 SingleTurnMetric：KeyTermCoverage 走 evaluate()"))
    custom = KeyTermCoverage()
    print(kv("custom_metric_contract", {"name": custom.name,
                                         "required_columns": list(custom.required_columns),
                                         "output_type": custom.output_type.value}))
    dataset = make_dataset()
    result = evaluate(dataset, metrics=[KeyTermCoverage()])
    print(kv("aggregate", {k: round(v, 6) for k, v in sorted(result.aggregate().items())}))
    per_sample = result.per_sample(0)
    print(kv("sample_0", {k: round(v, 6) for k, v in sorted(per_sample.items())}))

    print(section("结论"))
    print("- DiscreteMetric 第一档记 1.0、其余记 0.0；取值域为空时构造期抛 ValidationError。")
    print("- AspectCritic 与 RubricsScore 同样继承 SingleTurnMetric，judge 脚本优先、缺省回落文本归一。")
    print("- 自定义指标只需实现 name / required_columns / _score，即可直接传入 evaluate() 的 metrics 列表。")


if __name__ == "__main__":
    main()
