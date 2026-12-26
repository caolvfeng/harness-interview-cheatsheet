# -*- coding: utf-8 -*-
"""test_08_metrics_generation.py —— generation：Faithfulness / AnswerRelevancy / AnswerCorrectness。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import ValidationError  # noqa: E402
from mini_ragas.judge import ScriptedJudge  # noqa: E402
from mini_ragas.metrics_generation import (  # noqa: E402
    AnswerCorrectness,
    AnswerRelevancy,
    Faithfulness,
)
from mini_ragas.schema import SingleTurnSample  # noqa: E402
from mini_ragas.utils import is_nan  # noqa: E402


def _sample(**kw) -> SingleTurnSample:
    defaults = dict(user_input="q", response="a", retrieved_contexts=["c"], reference="g")
    defaults.update(kw)
    return SingleTurnSample(**defaults)


class TestFaithfulness(unittest.TestCase):
    def test_name_and_columns(self) -> None:
        metric = Faithfulness()
        self.assertEqual(metric.name, "faithfulness")
        self.assertEqual(metric.required_columns, ("response", "retrieved_contexts"))

    def test_all_supported(self) -> None:
        result = Faithfulness().score(_sample(
            response="冷链专线连接广州与深圳。",
            retrieved_contexts=["冷链专线连接广州与深圳。"],
        ))
        self.assertEqual(result.score, 1.0)

    def test_partial_supported(self) -> None:
        result = Faithfulness().score(_sample(
            response="冷链专线连接广州。冷藏车厢每月消毒一次。",
            retrieved_contexts=["冷链专线连接广州与深圳。"],
        ))
        self.assertAlmostEqual(result.score, 0.5, places=6)
        self.assertEqual(len(result.metadata["unsupported_claims"]), 1)

    def test_empty_response_is_nan(self) -> None:
        result = Faithfulness().score(_sample(response="", retrieved_contexts=["c"]))
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "response has no claims")

    def test_metadata_claims_split(self) -> None:
        result = Faithfulness().score(_sample(
            response="甲。乙。", retrieved_contexts=["甲"]))
        self.assertEqual(result.metadata["supported_claims"], ["甲"])
        self.assertEqual(result.metadata["unsupported_claims"], ["乙"])


class TestAnswerRelevancy(unittest.TestCase):
    def test_name_columns_default_strictness(self) -> None:
        metric = AnswerRelevancy()
        self.assertEqual(metric.name, "answer_relevancy")
        self.assertEqual(metric.required_columns, ("user_input", "response"))
        self.assertEqual(metric.strictness, 3)

    def test_strictness_nonpositive_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            AnswerRelevancy(strictness=0)
        self.assertIn("strictness must be positive", str(ctx.exception))

    def test_same_question_cosine_one(self) -> None:
        judge = ScriptedJudge({
            ("answer_relevancy", "0"): ["冷链专线连接哪两座城市？"],
            ("answer_relevancy", "1"): ["冷链专线连接哪两座城市？"],
            ("answer_relevancy", "2"): ["冷链专线连接哪两座城市？"],
        })
        result = AnswerRelevancy(judge=judge).score(_sample(
            user_input="冷链专线连接哪两座城市？", response="连接广州深圳。"))
        self.assertAlmostEqual(result.score, 1.0, places=6)

    def test_all_noncommittal_multiplied_by_zero(self) -> None:
        judge = ScriptedJudge({
            ("answer_relevancy", "0"): ["不知道"],
            ("answer_relevancy", "1"): ["也许吧"],
            ("answer_relevancy", "2"): ["不确定"],
        })
        result = AnswerRelevancy(judge=judge).score(_sample(
            user_input="q", response="含糊回答"))
        self.assertEqual(result.score, 0.0)
        self.assertTrue(result.metadata["all_noncommittal"])

    def test_no_reverse_questions_is_nan(self) -> None:
        judge = ScriptedJudge({
            ("answer_relevancy", "0"): [""],
            ("answer_relevancy", "1"): [""],
            ("answer_relevancy", "2"): [""],
        })
        result = AnswerRelevancy(judge=judge).score(_sample(user_input="q", response="x"))
        self.assertTrue(is_nan(result.score))
        self.assertEqual(result.reason, "no reverse questions")

    def test_fallback_uses_response_sentences(self) -> None:
        # 无 judge 时反向问题回退回答句子。
        result = AnswerRelevancy().score(_sample(
            user_input="冷链专线", response="冷链专线。另一句。"))
        self.assertEqual(len(result.metadata["questions"]), 2)

    def test_metadata_similarities(self) -> None:
        judge = ScriptedJudge({
            ("answer_relevancy", "0"): ["q"], ("answer_relevancy", "1"): ["q"],
            ("answer_relevancy", "2"): ["q"],
        })
        result = AnswerRelevancy(judge=judge).score(_sample(user_input="q", response="r"))
        self.assertEqual(len(result.metadata["similarities"]), 3)


class TestAnswerCorrectness(unittest.TestCase):
    def test_name_columns_default_weights(self) -> None:
        metric = AnswerCorrectness()
        self.assertEqual(metric.name, "answer_correctness")
        self.assertEqual(metric.required_columns, ("reference", "response"))
        self.assertEqual(metric.weights, (0.75, 0.25))

    def test_weights_must_be_pair(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            AnswerCorrectness(weights=(0.5,))
        self.assertIn("weights must be a", str(ctx.exception))

    def test_weights_zero_semantic_skips_embedding(self) -> None:
        metric = AnswerCorrectness(weights=(1.0, 0.0))
        self.assertIsNone(metric.embeddings)

    def test_positive_semantic_builds_embedding(self) -> None:
        metric = AnswerCorrectness(weights=(0.75, 0.25))
        self.assertIsNotNone(metric.embeddings)

    def test_tp_fp_fn_counts(self) -> None:
        result = AnswerCorrectness(weights=(1.0, 0.0)).score(_sample(
            reference="广州。深圳", response="广州。"))
        self.assertEqual(result.metadata["tp"], 1)
        self.assertEqual(result.metadata["fp"], 0)
        self.assertEqual(result.metadata["fn"], 1)

    def test_factuality_partial_recall(self) -> None:
        # tp=1, fp=0, fn=1：P=1, R=0.5 → F1=0.666667。
        result = AnswerCorrectness(weights=(1.0, 0.0)).score(_sample(
            reference="广州。深圳", response="广州。"))
        self.assertAlmostEqual(result.metadata["factuality"], 0.666667, places=6)

    def test_perfect_answer_factuality_one(self) -> None:
        result = AnswerCorrectness(weights=(1.0, 0.0)).score(_sample(
            reference="广州。深圳", response="广州。深圳"))
        self.assertEqual(result.metadata["tp"], 2)
        self.assertEqual(result.metadata["fn"], 0)
        self.assertEqual(result.metadata["fp"], 0)

    def test_score_is_weighted_sum(self) -> None:
        result = AnswerCorrectness(weights=(0.75, 0.25)).score(_sample(
            reference="广州。深圳", response="广州。"))
        expected = 0.75 * result.metadata["factuality"] + 0.25 * result.metadata["semantic"]
        self.assertAlmostEqual(result.score, expected, places=5)


if __name__ == "__main__":
    unittest.main()
