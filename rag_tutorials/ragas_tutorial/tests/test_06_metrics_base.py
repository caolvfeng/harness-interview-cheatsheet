# -*- coding: utf-8 -*-
"""test_06_metrics_base.py —— metrics_base.py：Metric 契约、单/多轮分流与列校验顺序。"""
from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import MissingColumnError, ValidationError  # noqa: E402
from mini_ragas.metrics_base import (  # noqa: E402
    Metric,
    MetricOutputType,
    MetricType,
    MultiTurnMetric,
    SingleTurnMetric,
)
from mini_ragas.result import MetricResult  # noqa: E402
from mini_ragas.schema import MultiTurnSample, SingleTurnSample  # noqa: E402


class _ProbeSingle(SingleTurnMetric):
    name = "probe_single"
    required_columns = ("response",)

    def __init__(self) -> None:
        self.name = "probe_single"
        self.required_columns = ("response",)
        self.output_type = MetricOutputType.CONTINUOUS

    def _score(self, sample: SingleTurnSample) -> MetricResult:
        return MetricResult(name=self.name, score=1.0, reason="ok")


class _ProbeMulti(MultiTurnMetric):
    name = "probe_multi"
    required_columns = ("reference_tool_calls",)

    def __init__(self) -> None:
        self.name = "probe_multi"
        self.required_columns = ("reference_tool_calls",)
        self.output_type = MetricOutputType.CONTINUOUS

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        return MetricResult(name=self.name, score=0.5, reason="ok")


class TestEnums(unittest.TestCase):
    def test_output_type_values(self) -> None:
        self.assertEqual(MetricOutputType.BINARY.value, "binary")
        self.assertEqual(MetricOutputType.DISCRETE.value, "discrete")
        self.assertEqual(MetricOutputType.CONTINUOUS.value, "continuous")
        self.assertEqual(MetricOutputType.RANKING.value, "ranking")

    def test_metric_type_values(self) -> None:
        self.assertEqual(MetricType.SINGLE_TURN.value, "single_turn")
        self.assertEqual(MetricType.MULTI_TURN.value, "multi_turn")


class TestMetricContract(unittest.TestCase):
    def test_default_name_from_class(self) -> None:
        class SomeProbe(Metric):
            pass

        self.assertEqual(SomeProbe().name, "some_probe")

    def test_default_columns_and_output(self) -> None:
        metric = _ProbeSingle()
        self.assertEqual(metric.required_columns, ("response",))
        self.assertIs(metric.output_type, MetricOutputType.CONTINUOUS)
        self.assertIs(metric.metric_type, MetricType.SINGLE_TURN)

    def test_score_fills_result_name(self) -> None:
        sample = SingleTurnSample(response="回答")
        result = _ProbeSingle().score(sample)
        self.assertEqual(result.name, "probe_single")
        self.assertEqual(result.score, 1.0)

    def test_score_type_mismatch_raises(self) -> None:
        sample = MultiTurnSample(user_input=[], reference_tool_calls=[])
        with self.assertRaises(ValidationError) as ctx:
            _ProbeSingle().score(sample)
        self.assertIn("expects SingleTurnSample", str(ctx.exception))

    def test_multi_metric_rejects_single_turn(self) -> None:
        sample = SingleTurnSample(response="a")
        with self.assertRaises(ValidationError) as ctx:
            _ProbeMulti().score(sample)
        self.assertIn("expects MultiTurnSample", str(ctx.exception))

    def test_missing_column_raises(self) -> None:
        sample = SingleTurnSample(response=None)
        with self.assertRaises(MissingColumnError) as ctx:
            _ProbeSingle().score(sample)
        self.assertIn("response", str(ctx.exception))

    def test_type_check_precedes_column_check(self) -> None:
        # 类型不符时先抛 ValidationError，而不是 MissingColumnError。
        sample = SingleTurnSample(response=None)
        with self.assertRaises(ValidationError):
            _ProbeMulti().score(sample)

    def test_ascore_returns_same_result(self) -> None:
        sample = SingleTurnSample(response="回答")
        result = asyncio.run(_ProbeSingle().ascore(sample))
        self.assertEqual(result.score, 1.0)


class TestBaseMetricNotScoreable(unittest.TestCase):
    def test_base_score_raises_not_implemented(self) -> None:
        metric = Metric()
        with self.assertRaises(NotImplementedError):
            metric._score(SingleTurnSample(response="x"))


if __name__ == "__main__":
    unittest.main()
