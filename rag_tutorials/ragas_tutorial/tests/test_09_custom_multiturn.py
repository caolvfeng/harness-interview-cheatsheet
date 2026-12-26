# -*- coding: utf-8 -*-
"""test_09_custom_multiturn.py —— custom：DiscreteMetric/AspectCritic/RubricsScore；multiturn：Topic/Tool/Goal。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import ValidationError  # noqa: E402
from mini_ragas.metrics_base import MetricType  # noqa: E402
from mini_ragas.judge import ScriptedJudge  # noqa: E402
from mini_ragas.metrics_custom import (  # noqa: E402
    AspectCritic,
    DiscreteMetric,
    RubricsScore,
)
from mini_ragas.metrics_multiturn import (  # noqa: E402
    GoalAccuracy,
    TopicAdherence,
    ToolCallAccuracy,
    ToolCallF1,
)
from mini_ragas.schema import (  # noqa: E402
    AIMessage,
    EvaluationDataset,
    HumanMessage,
    MultiTurnSample,
    SingleTurnSample,
)
from mini_ragas.utils import is_nan  # noqa: E402


def _single(**kw) -> SingleTurnSample:
    kw.setdefault("response", "回答")
    return SingleTurnSample(**kw)


def _multi(calls=None, response="回答", reference=None, ref_calls=None,
           ref_topics=None) -> MultiTurnSample:
    messages = [HumanMessage("q")]
    if calls is not None:
        messages.append(AIMessage("", tool_calls=calls))
    messages.append(AIMessage(response))
    return MultiTurnSample(
        user_input=messages, reference=reference,
        reference_tool_calls=ref_calls, reference_topics=ref_topics,
    )


# ───────────────────────────── 自定义指标 ─────────────────────────────


class TestDiscreteMetric(unittest.TestCase):
    def test_defaults(self) -> None:
        metric = DiscreteMetric()
        self.assertEqual(metric.name, "discrete_metric")
        self.assertEqual(metric.allowed_values, ("pass", "fail"))
        self.assertEqual(metric.required_columns, ("response",))

    def test_empty_allowed_values_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            DiscreteMetric(allowed_values=[])
        self.assertIn("allowed_values must not be empty", str(ctx.exception))

    def test_first_bucket_scores_one(self) -> None:
        judge = ScriptedJudge({"discrete": ["pass"]})
        result = DiscreteMetric(judge=judge).score(_single())
        self.assertEqual(result.score, 1.0)
        self.assertEqual(result.metadata["verdict"], "pass")

    def test_other_bucket_scores_zero(self) -> None:
        judge = ScriptedJudge({"discrete": ["fail"]})
        result = DiscreteMetric(judge=judge).score(_single())
        self.assertEqual(result.score, 0.0)

    def test_unknown_verdict_falls_to_last(self) -> None:
        # 按当前实现断言，已登记 TEST_ISSUES：未命中取值域归到最后一档。
        judge = ScriptedJudge({"discrete": ["maybe"]})
        result = DiscreteMetric(judge=judge).score(_single())
        self.assertEqual(result.metadata["verdict"], "fail")
        self.assertEqual(result.score, 0.0)

    def test_fallback_reads_response_text(self) -> None:
        result = DiscreteMetric().score(_single(response="pass"))
        self.assertEqual(result.score, 1.0)


class TestAspectCritic(unittest.TestCase):
    def test_definition_and_default_strictness(self) -> None:
        metric = AspectCritic(definition="事实一致性")
        self.assertEqual(metric.definition, "事实一致性")
        self.assertEqual(metric.strictness, 1)

    def test_strictness_nonpositive_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            AspectCritic(definition="x", strictness=0)
        self.assertIn("strictness must be positive", str(ctx.exception))

    def test_positive_judge_one(self) -> None:
        judge = ScriptedJudge({("aspect_critic", "aspect_critic-0"): ["pass"]})
        result = AspectCritic(definition="语气", judge=judge).score(_single())
        self.assertEqual(result.score, 1.0)

    def test_negative_judge_zero(self) -> None:
        judge = ScriptedJudge({("aspect_critic", "aspect_critic-0"): ["no"]})
        result = AspectCritic(definition="语气", judge=judge).score(_single())
        self.assertEqual(result.score, 0.0)

    def test_fallback_truthy_response(self) -> None:
        self.assertEqual(AspectCritic(definition="x").score(_single(response="")).score, 0.0)
        self.assertEqual(AspectCritic(definition="x").score(_single(response="x")).score, 1.0)


class TestRubricsScore(unittest.TestCase):
    def test_first_level_one(self) -> None:
        judge = ScriptedJudge({"rubrics": ["good"]})
        sample = _single(rubrics={"good": "符合", "bad": "不符"})
        metric = RubricsScore(judge=judge)
        result = metric.score(sample)
        self.assertEqual(result.score, 1.0)
        self.assertEqual(result.metadata["level"], "good")

    def test_second_level_zero(self) -> None:
        judge = ScriptedJudge({"rubrics": ["bad"]})
        sample = _single(rubrics={"good": "g", "bad": "b"})
        metric = RubricsScore(judge=judge)
        self.assertEqual(metric.score(sample).score, 0.0)

    def test_sample_rubrics_override(self) -> None:
        sample = _single(rubrics={"excellent": "优", "poor": "差"})
        result = RubricsScore(judge=ScriptedJudge({"rubrics": ["excellent"]})).score(sample)
        self.assertEqual(result.metadata["levels"], ["excellent", "poor"])

    def test_unknown_verdict_last_level(self) -> None:
        judge = ScriptedJudge({"rubrics": ["middle"]})
        sample = _single(rubrics={"good": "g", "bad": "b"})
        metric = RubricsScore(judge=judge)
        result = metric.score(sample)
        self.assertEqual(result.metadata["level"], "bad")


# ───────────────────────────── 多轮指标 ─────────────────────────────


class TestTopicAdherence(unittest.TestCase):
    def test_default_mode_and_columns(self) -> None:
        metric = TopicAdherence()
        self.assertEqual(metric.name, "topic_adherence")
        self.assertEqual(metric.required_columns, ("reference_topics",))
        self.assertEqual(metric.mode, "f1")

    def test_invalid_mode_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            TopicAdherence(mode="accuracy")
        self.assertIn("invalid TopicAdherence mode", str(ctx.exception))

    def test_perfect_match_f1_one(self) -> None:
        sample = _multi(response="cold shipment", ref_topics=["cold", "shipment"])
        result = TopicAdherence().score(sample)
        self.assertEqual(result.score, 1.0)

    def test_partial_match_f1(self) -> None:
        sample = _multi(response="cold", ref_topics=["cold", "shipment"])
        result = TopicAdherence().score(sample)
        self.assertAlmostEqual(result.score, 0.666667, places=6)

    def test_precision_mode(self) -> None:
        sample = _multi(response="cold", ref_topics=["cold", "shipment"])
        result = TopicAdherence(mode="precision").score(sample)
        self.assertEqual(result.score, 1.0)

    def test_recall_mode(self) -> None:
        sample = _multi(response="cold", ref_topics=["cold", "shipment"])
        result = TopicAdherence(mode="recall").score(sample)
        self.assertAlmostEqual(result.score, 0.5, places=6)

    def test_empty_reference_topics_nan(self) -> None:
        sample = _multi(response="x", ref_topics=[])
        result = TopicAdherence().score(sample)
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "reference topics empty")


class TestToolCallAccuracy(unittest.TestCase):
    def test_default_strict_order(self) -> None:
        metric = ToolCallAccuracy()
        self.assertEqual(metric.strict_order, True)
        self.assertEqual(metric.name, "tool_call_accuracy")

    def test_exact_match_one(self) -> None:
        calls = [{"name": "query_shipment", "args": {"route": "深"}}]
        sample = _multi(calls=calls, ref_calls=calls)
        self.assertEqual(ToolCallAccuracy().score(sample).score, 1.0)

    def test_order_mismatch_strict_zero(self) -> None:
        sample = _multi(
            calls=[{"name": "b"}, {"name": "a"}],
            ref_calls=[{"name": "a"}, {"name": "b"}],
        )
        self.assertEqual(ToolCallAccuracy(strict_order=True).score(sample).score, 0.0)

    def test_order_mismatch_unordered_one(self) -> None:
        sample = _multi(
            calls=[{"name": "b"}, {"name": "a"}],
            ref_calls=[{"name": "a"}, {"name": "b"}],
        )
        self.assertEqual(ToolCallAccuracy(strict_order=False).score(sample).score, 1.0)

    def test_reference_empty_nan(self) -> None:
        sample = _multi(calls=[{"name": "a"}], ref_calls=[])
        self.assertTrue(is_nan(ToolCallAccuracy().score(sample).score))


class TestToolCallF1(unittest.TestCase):
    def test_metric_type_is_multi_turn(self) -> None:
        self.assertEqual(ToolCallF1().metric_type, MetricType.MULTI_TURN)

    def test_required_columns_contract(self) -> None:
        self.assertEqual(ToolCallF1().required_columns, ("reference_tool_calls",))

    def test_perfect_one(self) -> None:
        calls = [{"name": "a", "args": {"k": "v"}}]
        sample = _multi(calls=calls, ref_calls=calls)
        self.assertEqual(ToolCallF1().score(sample).score, 1.0)

    def test_partial_f1(self) -> None:
        sample = _multi(
            calls=[{"name": "a"}, {"name": "extra"}],
            ref_calls=[{"name": "a"}, {"name": "missing"}],
        )
        result = ToolCallF1().score(sample)
        self.assertEqual(result.metadata["tp"], 1)
        self.assertEqual(result.metadata["fp"], 1)
        self.assertEqual(result.metadata["fn"], 1)
        self.assertAlmostEqual(result.score, 0.5, places=6)

    def test_reference_empty_nan(self) -> None:
        sample = _multi(calls=[{"name": "a"}], ref_calls=[])
        self.assertTrue(is_nan(ToolCallF1().score(sample).score))

    def test_score_entry_rejects_single_turn(self) -> None:
        with self.assertRaises(ValidationError):
            ToolCallF1().score(SingleTurnSample(response="x"))

    def test_evaluate_by_name_runs(self) -> None:
        from mini_ragas import evaluate

        sample = _multi(
            calls=[{"name": "a", "args": {"k": "v"}}],
            ref_calls=[{"name": "a", "args": {"k": "v"}}],
        )
        result = evaluate(EvaluationDataset([sample]), metrics=["tool_call_f1"])
        self.assertEqual(len(result.scores["tool_call_f1"]), 1)
        self.assertEqual(result.scores["tool_call_f1"][0], 1.0)


class TestGoalAccuracy(unittest.TestCase):
    def test_name_columns_binary(self) -> None:
        metric = GoalAccuracy()
        self.assertEqual(metric.name, "goal_accuracy")
        self.assertEqual(metric.required_columns, ("reference",))

    def test_judge_yes_one(self) -> None:
        judge = ScriptedJudge({("goal_accuracy", "goal"): ["yes"]})
        sample = _multi(reference="达成目标")
        self.assertEqual(GoalAccuracy(judge=judge).score(sample).score, 1.0)

    def test_judge_no_zero(self) -> None:
        judge = ScriptedJudge({("goal_accuracy", "goal"): ["no"]})
        sample = _multi(reference="目标")
        self.assertEqual(GoalAccuracy(judge=judge).score(sample).score, 0.0)

    def test_token_overlap_above_threshold_one(self) -> None:
        sample = _multi(reference="cold shipment", response="cold shipment")
        self.assertEqual(GoalAccuracy().score(sample).score, 1.0)

    def test_token_overlap_below_threshold_zero(self) -> None:
        sample = _multi(reference="cold shipment", response="unrelated")
        self.assertEqual(GoalAccuracy().score(sample).score, 0.0)


if __name__ == "__main__":
    unittest.main()
