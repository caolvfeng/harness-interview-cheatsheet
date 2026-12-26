# -*- coding: utf-8 -*-
"""test_07_metrics_retrieval.py —— retrieval：ContextPrecision / Recall / EntityRecall / NoiseSensitivity。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import ValidationError  # noqa: E402
from mini_ragas.judge import ScriptedJudge  # noqa: E402
from mini_ragas.metrics_retrieval import (  # noqa: E402
    ContextEntityRecall,
    ContextPrecision,
    ContextRecall,
    NoiseSensitivity,
)
from mini_ragas.schema import SingleTurnSample  # noqa: E402
from mini_ragas.utils import is_nan  # noqa: E402


def _judge(verdicts: dict[tuple[str, str], list[str]]) -> ScriptedJudge:
    return ScriptedJudge(verdicts)


def _sample(contexts, reference=None, reference_contexts=None) -> SingleTurnSample:
    return SingleTurnSample(
        user_input="q",
        retrieved_contexts=list(contexts),
        reference=reference,
        reference_contexts=reference_contexts,
        response="a",
    )


class TestContextPrecision(unittest.TestCase):
    def test_name_and_columns(self) -> None:
        metric = ContextPrecision()
        self.assertEqual(metric.name, "context_precision")
        self.assertEqual(metric.required_columns, ("retrieved_contexts",))

    def test_all_relevant_score_one(self) -> None:
        judge = _judge({("context_precision", "0"): ["relevant"],
                         ("context_precision", "1"): ["relevant"]})
        result = ContextPrecision(judge=judge).score(
            _sample(["上下文一", "上下文二"]))
        self.assertEqual(result.score, 1.0)

    def test_mixed_flags_precision_at_k(self) -> None:
        # flags=[T,F,T]：precisions 1/1=1.0, 2/3=0.666667 → 均值 0.833333。
        judge = _judge({("context_precision", "0"): ["relevant"],
                         ("context_precision", "1"): ["irrelevant"],
                         ("context_precision", "2"): ["relevant"]})
        result = ContextPrecision(judge=judge).score(
            _sample(["c1", "c2", "c3"]))
        self.assertAlmostEqual(result.score, 0.833333, places=6)
        self.assertEqual(result.metadata["flags"], [True, False, True])

    def test_no_relevant_is_nan(self) -> None:
        judge = _judge({("context_precision", "0"): ["irrelevant"],
                         ("context_precision", "1"): ["irrelevant"]})
        result = ContextPrecision(judge=judge).score(_sample(["c1", "c2"]))
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "no relevant context")

    def test_fallback_overlap_without_judge(self) -> None:
        result = ContextPrecision().score(_sample(
            ["冷链专线连接广州与深圳", "完全无关的另一段文字"],
            reference_contexts=["冷链专线连接广州与深圳"],
        ))
        self.assertEqual(result.metadata["flags"][0], True)
        self.assertFalse(result.metadata["flags"][1])

    def test_reason_text(self) -> None:
        judge = _judge({("context_precision", "0"): ["relevant"]})
        result = ContextPrecision(judge=judge).score(_sample(["c1"]))
        self.assertIn("precision@k", result.reason)


class TestContextRecall(unittest.TestCase):
    def test_name_and_columns(self) -> None:
        metric = ContextRecall()
        self.assertEqual(metric.name, "context_recall")
        self.assertEqual(metric.required_columns, ("reference", "retrieved_contexts"))

    def test_full_support(self) -> None:
        result = ContextRecall().score(_sample(
            ["冷链专线连接广州与深圳"], reference="冷链专线连接广州与深圳"))
        self.assertEqual(result.score, 1.0)

    def test_half_claims_supported(self) -> None:
        # reference 两句：广州 / 深圳；上下文只覆盖广州。
        result = ContextRecall().score(_sample(
            ["广州"], reference="广州。深圳"))
        self.assertAlmostEqual(result.score, 0.5, places=6)
        self.assertEqual(result.metadata["supported"], 1)
        self.assertEqual(result.metadata["total"], 2)

    def test_empty_reference_is_nan(self) -> None:
        result = ContextRecall().score(_sample(["c"], reference=""))
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "reference has no claims")

    def test_reason_text(self) -> None:
        result = ContextRecall().score(_sample(["广州"], reference="广州。深圳"))
        self.assertIn("claims supported", result.reason)


class TestContextEntityRecall(unittest.TestCase):
    def test_name_and_columns(self) -> None:
        metric = ContextEntityRecall()
        self.assertEqual(metric.name, "context_entity_recall")
        self.assertEqual(metric.required_columns, ("reference", "retrieved_contexts"))

    def test_full_entity_recall(self) -> None:
        result = ContextEntityRecall().score(_sample(
            ["星舟物流运营冷链专线"], reference="星舟物流冷链专线"))
        self.assertEqual(result.score, 1.0)

    def test_partial_entity_recall(self) -> None:
        result = ContextEntityRecall().score(_sample(
            ["星舟物流"], reference="星舟物流冷链专线"))
        self.assertLess(result.score, 1.0)
        self.assertGreater(result.score, 0.0)

    def test_empty_reference_entities_nan(self) -> None:
        result = ContextEntityRecall().score(_sample(["c"], reference=""))
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "reference has no entities")

    def test_metadata_overlap(self) -> None:
        result = ContextEntityRecall().score(_sample(
            ["星舟物流"], reference="星舟物流冷链专线"))
        self.assertIn("overlap", result.metadata)
        self.assertIn("reference", result.metadata)


class TestNoiseSensitivity(unittest.TestCase):
    def test_name_columns_default_mode(self) -> None:
        metric = NoiseSensitivity()
        self.assertEqual(metric.name, "noise_sensitivity")
        self.assertEqual(metric.required_columns, ("retrieved_contexts",))
        self.assertEqual(metric.mode, "relevant")

    def test_invalid_mode_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            NoiseSensitivity(mode="strict")
        self.assertIn("invalid NoiseSensitivity mode", str(ctx.exception))

    def test_relevant_mode_mean_rank(self) -> None:
        judge = _judge({("noise_sensitivity", "0"): ["relevant"],
                         ("noise_sensitivity", "1"): ["relevant"]})
        result = NoiseSensitivity(mode="relevant", judge=judge).score(
            _sample(["c1", "c2"]))
        # 相对位次 1/2、2/2 → 均值 0.75。
        self.assertAlmostEqual(result.score, 0.75, places=6)

    def test_relevant_mode_no_relevant_is_nan(self) -> None:
        judge = _judge({("noise_sensitivity", "0"): ["irrelevant"]})
        result = NoiseSensitivity(mode="relevant", judge=judge).score(_sample(["c1"]))
        self.assertTrue(is_nan(result.score))

    def test_irrelevant_mode_top_half_fraction(self) -> None:
        # 噪声 2 条：1 条在上半区；noise_top/noise_total = 1/2。
        judge = _judge({("noise_sensitivity", "0"): ["irrelevant"],
                         ("noise_sensitivity", "1"): ["relevant"],
                         ("noise_sensitivity", "2"): ["irrelevant"],
                         ("noise_sensitivity", "3"): ["relevant"]})
        result = NoiseSensitivity(mode="irrelevant", judge=judge).score(
            _sample(["c1", "c2", "c3", "c4"]))
        self.assertAlmostEqual(result.score, 0.5, places=6)
        self.assertEqual(result.metadata["mode"], "irrelevant")

    def test_no_contexts_is_nan(self) -> None:
        result = NoiseSensitivity().score(_sample([]))
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "no contexts")

    def test_irrelevant_mode_no_noise_is_zero(self) -> None:
        judge = _judge({("noise_sensitivity", "0"): ["relevant"],
                         ("noise_sensitivity", "1"): ["relevant"]})
        result = NoiseSensitivity(mode="irrelevant", judge=judge).score(
            _sample(["c1", "c2"]))
        self.assertEqual(result.score, 0.0)


if __name__ == "__main__":
    unittest.main()
