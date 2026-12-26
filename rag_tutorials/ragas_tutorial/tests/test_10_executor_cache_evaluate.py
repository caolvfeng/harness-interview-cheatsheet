# -*- coding: utf-8 -*-
"""test_10_executor_cache_evaluate.py —— executor / cache / evaluate：执行配置、并发、缓存与批量评测入口。"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from _support import default_judge, make_dataset  # noqa: E402

from mini_ragas import (  # noqa: E402
    ERROR_REGISTRY,
    EvaluationDataset,
    ScriptedJudge,
    TokenUsage,
    evaluate,
    resolve_metric,
)
from mini_ragas.cache import FileCache, InMemoryCache, cacher  # noqa: E402
from mini_ragas.errors import (  # noqa: E402
    CacheKeyError,
    MetricExecutionError,
    MissingColumnError,
    RagasError,
    ValidationError,
)
from mini_ragas.executor import Executor, RunConfig  # noqa: E402
from mini_ragas.metrics_base import Metric  # noqa: E402
from mini_ragas.result import MetricResult  # noqa: E402
from mini_ragas.schema import SingleTurnSample  # noqa: E402
from mini_ragas.utils import is_nan  # noqa: E402


class TestRunConfig(unittest.TestCase):
    def test_defaults(self) -> None:
        cfg = RunConfig()
        self.assertEqual(cfg.timeout, 180)
        self.assertEqual(cfg.max_retries, 10)
        self.assertEqual(cfg.max_wait, 60)
        self.assertEqual(cfg.max_workers, 16)
        self.assertEqual(cfg.seed, 42)

    def test_nonpositive_workers_raises(self) -> None:
        with self.assertRaises(ValidationError):
            RunConfig(max_workers=0)

    def test_negative_retries_raises(self) -> None:
        with self.assertRaises(ValidationError):
            RunConfig(max_retries=-1)

    def test_exception_types_default(self) -> None:
        self.assertEqual(RunConfig().exception_types, (Exception,))


class TestExecutor(unittest.TestCase):
    def test_default_flags(self) -> None:
        ex = Executor()
        self.assertFalse(ex.raise_exceptions)
        self.assertTrue(ex.show_progress)
        self.assertIsNone(ex.batch_size)

    def test_order_preserved(self) -> None:
        self.assertEqual(Executor().run([lambda: 1, lambda: 2, lambda: 3]), [1, 2, 3])

    def test_failure_degrades_to_nan(self) -> None:
        result = Executor().run([lambda: (_ for _ in ()).throw(RuntimeError("boom"))])
        self.assertTrue(is_nan(result[0]))

    def test_raise_exceptions_propagates(self) -> None:
        with self.assertRaises(MetricExecutionError) as ctx:
            Executor(raise_exceptions=True).run([lambda: 1 / 0])
        self.assertIn("job failed after", str(ctx.exception))

    def test_retry_attempts(self) -> None:
        calls = {"n": 0}

        def always_fail() -> None:
            calls["n"] += 1
            raise RuntimeError("x")

        Executor(RunConfig(max_retries=1)).run([always_fail])
        self.assertEqual(calls["n"], 2)

    def test_timeout_degrades_to_nan(self) -> None:
        ex = Executor(RunConfig(timeout=0.05, max_retries=0))
        result = ex.run([lambda: time.sleep(0.3)])
        self.assertTrue(is_nan(result[0]))

    def test_batch_size_splits_preserves_order(self) -> None:
        jobs = [lambda i=i: i for i in range(5)]
        self.assertEqual(Executor(batch_size=2).run(jobs), [0, 1, 2, 3, 4])

    def test_completed_counter(self) -> None:
        ex = Executor()
        ex.run([lambda: 1, lambda: 2])
        self.assertEqual(ex.completed, 2)


class TestInMemoryCache(unittest.TestCase):
    def test_set_get_has(self) -> None:
        cache = InMemoryCache()
        self.assertFalse(cache.has("k"))
        cache.set("k", "v")
        self.assertTrue(cache.has("k"))
        self.assertEqual(cache.get("k"), "v")

    def test_miss_raises(self) -> None:
        with self.assertRaises(CacheKeyError) as ctx:
            InMemoryCache().get("absent")
        self.assertIn("cache miss", str(ctx.exception))

    def test_clear_and_len(self) -> None:
        cache = InMemoryCache()
        cache.set("a", 1)
        cache.set("b", 2)
        self.assertEqual(len(cache), 2)
        cache.clear()
        self.assertEqual(len(cache), 0)


class TestFileCache(unittest.TestCase):
    def test_persist_and_reload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.json"
            cache = FileCache(str(path))
            cache.set("k", {"x": 1})
            reloaded = FileCache(str(path))
            self.assertEqual(reloaded.get("k"), {"x": 1})

    def test_clear_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.json"
            cache = FileCache(str(path))
            cache.set("k", 1)
            cache.clear()
            self.assertFalse(FileCache(str(path)).has("k"))

    def test_miss_raises(self) -> None:
        with self.assertRaises(CacheKeyError):
            FileCache().get("nope")

    def test_no_path_stays_in_memory(self) -> None:
        cache = FileCache()
        cache.set("k", 1)
        self.assertEqual(cache.get("k"), 1)


class TestCacher(unittest.TestCase):
    def test_none_cache_returns_original(self) -> None:
        def func(x: int) -> int:
            return x

        self.assertIs(cacher(None)(func), func)

    def test_hit_does_not_recompute(self) -> None:
        cache = InMemoryCache()
        calls = {"n": 0}

        @cacher(cache)
        def expensive(x: int) -> int:
            calls["n"] += 1
            return x * 2

        self.assertEqual(expensive(3), 6)
        self.assertEqual(expensive(3), 6)
        self.assertEqual(calls["n"], 1)

    def test_distinct_args_distinct_keys(self) -> None:
        cache = InMemoryCache()

        @cacher(cache)
        def add(a: int, b: int) -> int:
            return a + b

        add(1, 2)
        add(3, 4)
        self.assertEqual(len(cache), 2)


class TestResolveMetric(unittest.TestCase):
    def test_instance_passthrough(self) -> None:
        metric = Metric()
        self.assertIs(resolve_metric(metric, None, None), metric)

    def test_unknown_name_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resolve_metric("no_such_metric", None, None)
        self.assertIn("unknown metric", str(ctx.exception))

    def test_unsupported_type_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resolve_metric(123, None, None)
        self.assertIn("unsupported metric type", str(ctx.exception))

    def test_name_resolves_to_instance(self) -> None:
        metric = resolve_metric("faithfulness", None, None)
        self.assertEqual(metric.name, "faithfulness")


class TestEvaluateFlow(unittest.TestCase):
    def test_default_four_metrics_order(self) -> None:
        result = evaluate(make_dataset(), judge=default_judge())
        self.assertEqual(
            list(result.scores.keys()),
            ["answer_relevancy", "context_precision", "faithfulness", "context_recall"],
        )

    def test_scores_length_aligned_with_dataset(self) -> None:
        ds = make_dataset()
        result = evaluate(ds, judge=default_judge())
        for scores in result.scores.values():
            self.assertEqual(len(scores), len(ds))

    def test_missing_column_raises(self) -> None:
        rows = [
            {"user_input": "q", "retrieved_contexts": ["c"], "response": "a"},
        ]
        with self.assertRaises(MissingColumnError) as ctx:
            evaluate(EvaluationDataset.from_list(rows), metrics=["context_recall"],
                    judge=default_judge())
        self.assertIn("reference", str(ctx.exception))

    def test_multi_turn_metric_slots_nan_on_single_turn(self) -> None:
        result = evaluate(make_dataset(), metrics=["topic_adherence"],
                          judge=default_judge())
        for score in result.scores["topic_adherence"]:
            self.assertTrue(is_nan(score))

    def test_cost_none_without_parser(self) -> None:
        result = evaluate(make_dataset(), judge=default_judge())
        self.assertIsNone(result.cost)
        with self.assertRaises(RagasError) as ctx:
            result.total_tokens()
        self.assertIn("token usage is not recorded", str(ctx.exception))

    def test_cost_recorded_with_parser(self) -> None:
        result = evaluate(make_dataset(), judge=default_judge(),
                          token_usage_parser=lambda x: TokenUsage(1, 2, "mini-scripted"))
        self.assertIsNotNone(result.cost)
        self.assertEqual(result.total_tokens(), 0)
        self.assertEqual(result.cost.model, "mini-scripted")

    def test_dataset_accepts_dict_list(self) -> None:
        rows = [
            {"user_input": "q", "retrieved_contexts": ["c"], "response": "a",
             "reference": "g"},
        ]
        result = evaluate(rows, metrics=["faithfulness"], judge=default_judge())
        self.assertEqual(len(result.scores["faithfulness"]), 1)

    def test_aevaluate_async(self) -> None:
        async def run() -> None:
            from mini_ragas import aevaluate
            return await aevaluate(make_dataset(), judge=default_judge())

        result = asyncio.run(run())
        self.assertEqual(len(result.scores), 4)

    def test_failing_metric_raises_when_flag_true(self) -> None:
        class _Boom(Metric):
            name = "boom"
            required_columns = ("response",)

            def _score(self, sample: SingleTurnSample) -> MetricResult:
                raise ValueError("boom")

        ds = EvaluationDataset.from_list([
            {"user_input": "q", "response": "a", "reference": "g"},
        ])
        with self.assertRaises(MetricExecutionError):
            evaluate(ds, metrics=[_Boom()], raise_exceptions=True)

    def test_binary_columns_collected(self) -> None:
        result = evaluate(make_dataset(), metrics=["goal_accuracy"],
                          judge=ScriptedJudge({("goal_accuracy", "goal"): ["yes"]}))
        self.assertIn("goal_accuracy", result.binary_columns)


if __name__ == "__main__":
    unittest.main()
