# -*- coding: utf-8 -*-
"""test_11_report_gate_feedback.py —— report 切片/聚类/Markdown、gate 基线对比与门禁、feedback bad case 闭环。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from _support import multi_turn_sample  # noqa: E402

from mini_ragas import (  # noqa: E402
    Baseline,
    ComparisonResult,
    GateReport,
    append_to_dataset,
    bad_cases,
    bad_cases_to_samples,
    check_gate,
    cluster_failures,
    compare_runs,
    slice_scores,
    to_markdown,
)
from mini_ragas.errors import GateError, ValidationError  # noqa: E402
from mini_ragas.result import EvaluationResult, MetricResult  # noqa: E402
from mini_ragas.schema import EvaluationDataset, SingleTurnSample  # noqa: E402
from mini_ragas.utils import is_nan  # noqa: E402


def _rows() -> list[dict]:
    return [
        {"user_input": "q1", "response": "a1", "reference": "g1",
         "retrieved_contexts": ["c"], "persona_name": "p-1"},
        {"user_input": "q2", "response": "a2", "reference": "g2",
         "retrieved_contexts": ["c"], "persona_name": "p-1"},
        {"user_input": "q3", "response": "a3", "reference": "g3",
         "retrieved_contexts": ["c"], "persona_name": "p-2"},
    ]


def _result(scores: dict, reasons: dict[str, list[str]] | None = None) -> EvaluationResult:
    ds = EvaluationDataset.from_list(_rows())
    metric_results: dict[str, list[MetricResult]] = {}
    for metric, vals in scores.items():
        reasons = (reasons or {}).get(metric, [""] * len(vals))
        metric_results[metric] = [
            MetricResult(name=metric, score=v, reason=r)
            for v, r in zip(vals, reasons)
        ]
    return EvaluationResult(scores=scores, dataset=ds, metric_results=metric_results)


class TestSliceScores(unittest.TestCase):
    def test_slice_mean_by_persona(self) -> None:
        result = _result({"faithfulness": [1.0, 0.2, 0.5]})
        report = slice_scores(result, key_fn=lambda s, i: s.persona_name)
        self.assertAlmostEqual(report["p-1"]["faithfulness"], 0.6, places=6)
        self.assertAlmostEqual(report["p-2"]["faithfulness"], 0.5, places=6)

    def test_slice_empty_dataset(self) -> None:
        result = EvaluationResult(scores={"m": []}, dataset=EvaluationDataset([]))
        self.assertEqual(slice_scores(result, key_fn=lambda s, i: "x"), {})

    def test_slice_filters_nan(self) -> None:
        result = _result({"faithfulness": [1.0, float("nan"), 0.5]})
        report = slice_scores(result, key_fn=lambda s, i: s.persona_name)
        self.assertAlmostEqual(report["p-1"]["faithfulness"], 1.0, places=6)


class TestClusterFailures(unittest.TestCase):
    def test_cluster_below_threshold(self) -> None:
        result = _result(
            {"faithfulness": [1.0, 0.2, 0.5]},
            {"faithfulness": ["1/1 supported", "0/2 supported", "1/2 supported"]},
        )
        clusters = cluster_failures(result, "faithfulness", 0.6)
        self.assertEqual(sorted(clusters.keys()), ["0/2 supported", "1/2 supported"])
        self.assertEqual(len(clusters["1/2 supported"]), 1)

    def test_nan_scores_skipped(self) -> None:
        result = _result({"faithfulness": [float("nan"), 0.1]})
        clusters = cluster_failures(result, "faithfulness", 0.5)
        self.assertEqual(len(clusters), 1)

    def test_unknown_metric_empty(self) -> None:
        result = _result({"faithfulness": [1.0]})
        self.assertEqual(cluster_failures(result, "answer_relevancy", 0.5), {})

    def test_case_index_and_score(self) -> None:
        result = _result({"faithfulness": [0.1]},
                         {"faithfulness": ["bad: too little evidence"]})
        clusters = cluster_failures(result, "faithfulness", 0.5)
        case = clusters["bad"][0]
        self.assertEqual(case["index"], 0)
        self.assertAlmostEqual(case["score"], 0.1, places=6)


class TestToMarkdown(unittest.TestCase):
    def test_contains_aggregate_table(self) -> None:
        result = _result({"faithfulness": [1.0, 0.5]})
        markdown = to_markdown(result)
        self.assertIn("| 指标 | 均值 | 有效样本数 |", markdown)
        self.assertIn("faithfulness", markdown)

    def test_contains_per_sample_table(self) -> None:
        result = _result({"faithfulness": [1.0, 0.5, 0.2]})
        markdown = to_markdown(result)
        self.assertIn("## 逐样本得分", markdown)

    def test_contains_run_id(self) -> None:
        result = _result({"faithfulness": [1.0]})
        markdown = to_markdown(result)
        self.assertIn("run_id:", markdown)

    def test_nan_rendered_as_nan(self) -> None:
        result = _result({"faithfulness": [float("nan")]})
        self.assertIn("nan", to_markdown(result))


class TestGate(unittest.TestCase):
    def test_default_thresholds(self) -> None:
        from mini_ragas.gate import DEFAULT_THRESHOLDS
        self.assertEqual(DEFAULT_THRESHOLDS, {"faithfulness": -0.05})

    def test_baseline_fields(self) -> None:
        baseline = Baseline("release-v1", {"faithfulness": 0.8})
        self.assertEqual(baseline.name, "release-v1")
        self.assertEqual(baseline.scores, {"faithfulness": 0.8})

    def test_compare_delta(self) -> None:
        baseline = Baseline("v1", {"faithfulness": 0.8})
        result = compare_runs(baseline, {"faithfulness": 0.75})
        self.assertIsInstance(result, ComparisonResult)
        self.assertAlmostEqual(result.deltas["faithfulness"], -0.05, places=6)

    def test_compare_improved(self) -> None:
        baseline = Baseline("v1", {"faithfulness": 0.8})
        result = compare_runs(baseline, {"faithfulness": 0.9})
        self.assertAlmostEqual(result.deltas["faithfulness"], 0.1, places=6)

    def test_compare_nan_when_baseline_nan(self) -> None:
        baseline = Baseline("v1", {"faithfulness": float("nan")})
        result = compare_runs(baseline, {"faithfulness": 0.9})
        self.assertTrue(is_nan(result.deltas["faithfulness"]))

    def test_check_gate_passes(self) -> None:
        baseline = Baseline("v1", {"faithfulness": 0.8})
        comparison = compare_runs(baseline, {"faithfulness": 0.75})
        report = check_gate(comparison, {"faithfulness": -0.05})
        self.assertIsInstance(report, GateReport)
        self.assertTrue(report.passed)

    def test_check_gate_fails_below(self) -> None:
        baseline = Baseline("v1", {"faithfulness": 0.8})
        comparison = compare_runs(baseline, {"faithfulness": 0.7})
        report = check_gate(comparison, {"faithfulness": -0.05})
        self.assertFalse(report.passed)
        self.assertEqual(report.failures[0]["metric"], "faithfulness")

    def test_check_gate_unknown_metric_raises(self) -> None:
        baseline = Baseline("v1", {"faithfulness": 0.8})
        comparison = compare_runs(baseline, {"faithfulness": 0.8})
        with self.assertRaises(GateError) as ctx:
            check_gate(comparison, {"no_such_metric": -0.05})
        self.assertIn("metric not present", str(ctx.exception))

    def test_check_gate_nan_delta_fails(self) -> None:
        baseline = Baseline("v1", {"faithfulness": float("nan")})
        comparison = compare_runs(baseline, {"faithfulness": 0.8})
        report = check_gate(comparison, {"faithfulness": -0.05})
        self.assertFalse(report.passed)
        self.assertEqual(report.failures[0]["reason"], "score is NaN")

    def test_compare_accepts_evaluation_result(self) -> None:
        baseline = Baseline("v1", {"faithfulness": 0.8})
        result = _result({"faithfulness": [0.8]})
        comparison = compare_runs(baseline, result)
        self.assertIn("faithfulness", comparison.deltas)


class TestFeedback(unittest.TestCase):
    def test_bad_cases_below_threshold(self) -> None:
        result = _result({"faithfulness": [1.0, 0.2, 0.4]},
                          {"faithfulness": ["ok", "weak", "weak"]})
        cases = bad_cases(result, "faithfulness", 0.5)
        self.assertEqual([c["index"] for c in cases], [1, 2])

    def test_bad_cases_unknown_metric_raises(self) -> None:
        result = _result({"faithfulness": [1.0]})
        with self.assertRaises(ValidationError) as ctx:
            bad_cases(result, "no_such", 0.5)
        self.assertIn("metric not present", str(ctx.exception))

    def test_bad_cases_to_samples_deep_copy(self) -> None:
        result = _result({"faithfulness": [0.1]}, {"faithfulness": ["weak"]})
        dataset = EvaluationDataset.from_list(_rows())
        samples = bad_cases_to_samples(result, dataset, "faithfulness", 0.5)
        self.assertEqual(len(samples), 1)
        # 深拷贝：改动克隆不影响原样本。
        samples[0].retrieved_contexts = ["changed"]
        self.assertEqual(dataset[0].retrieved_contexts, ["c"])

    def test_multi_turn_clone_keeps_messages(self) -> None:
        dataset = EvaluationDataset([multi_turn_sample()])
        result = EvaluationResult(
            scores={"goal_accuracy": [0.0]}, dataset=dataset,
            metric_results={"goal_accuracy": [MetricResult(
                name="goal_accuracy", score=0.0, reason="miss")]},
        )
        samples = bad_cases_to_samples(result, dataset, "goal_accuracy", 0.5)
        self.assertEqual(len(samples), 1)
        self.assertEqual(len(samples[0].user_input), len(dataset[0].user_input))
        self.assertEqual(samples[0].tool_calls, dataset[0].tool_calls)

    def test_append_to_dataset_count(self) -> None:
        dataset = EvaluationDataset.from_list(_rows())
        new_samples = [
            SingleTurnSample(user_input="x1", response="y1"),
            SingleTurnSample(user_input="x2", response="y2"),
        ]
        count = append_to_dataset(dataset, new_samples)
        self.assertEqual(count, 2)
        self.assertEqual(len(dataset), 5)


if __name__ == "__main__":
    unittest.main()
