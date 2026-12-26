#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_observability_eval_config.py —— 覆盖指标记账、抽取 / 检索评测与配置校验。

口径：
- ``Metrics`` 计数器 / 直方图 / 事件流；``ProgressEvent`` 序号与载荷；
- ``extraction_report`` P/R/F1/coverage/duplicate_rate 手算可验证；``retrieval_report`` 结构；
- ``Config`` 默认值、``from_dict`` 未知键 / 非法值文案、``to_dict`` 往返。

全部离线，仅用 unittest 标准库。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from mini_lightrag import (  # noqa: E402
    EVENT_DELETE,
    EVENT_EXTRACTION,
    EVENT_PROGRESS,
    EVENT_QUERY,
    EVENT_RETRY,
    MAX_ASYNC,
    Config,
    Metrics,
    default_config,
    entity_names,
    extraction_report,
    f1_score,
    precision_recall,
    relation_keys,
    retrieval_report,
)
from mini_lightrag.errors import ValidationError  # noqa: E402


class TestMetrics(unittest.TestCase):
    """内存指标收集器口径。"""

    def test_counter_accumulates(self) -> None:
        m = Metrics()
        m.incr("documents")
        m.incr("documents", 3)
        self.assertEqual(m.counter("documents"), 4)
        self.assertEqual(m.counter("nope"), 0)

    def test_histogram_stats(self) -> None:
        m = Metrics()
        m.observe("tokens", 1.5)
        m.observe("tokens", 2.5)
        self.assertEqual(m.histogram_stats("tokens"), {"count": 2, "mean": 2.0, "max": 2.5})
        self.assertEqual(m.histogram_stats("nope"), {"count": 0, "mean": 0.0, "max": 0.0})

    def test_event_seq_and_fields(self) -> None:
        m = Metrics()
        e1 = m.record(EVENT_EXTRACTION, doc_id="d1", x=1)
        e2 = m.record(EVENT_RETRY, doc_id="d9", attempt=2)
        self.assertEqual((e1.seq, e2.seq), (1, 2))
        self.assertEqual(e2.event_type, EVENT_RETRY)
        self.assertEqual(e2.doc_id, "d9")
        self.assertEqual(e2.payload, {"attempt": 2})

    def test_set_progress_clamps_percent(self) -> None:
        m = Metrics()
        m.set_progress("d1", 150, "analyze")
        self.assertEqual(m.events[-1].payload["percent"], 100)
        m.set_progress("d1", -10, "pending")
        self.assertEqual(m.events[-1].payload["percent"], 0)

    def test_event_constants(self) -> None:
        self.assertEqual(
            (EVENT_EXTRACTION, EVENT_RETRY, EVENT_PROGRESS, EVENT_QUERY, EVENT_DELETE),
            ("extraction", "retry", "progress", "query", "delete"),
        )

    def test_snapshot_sorted_counters(self) -> None:
        m = Metrics()
        m.incr("b")
        m.incr("a")
        snapshot = m.snapshot()
        self.assertEqual(list(snapshot["counters"].keys()), ["a", "b"])
        self.assertEqual(len(snapshot["events"]), 0)

    def test_snapshot_events_preserve_order(self) -> None:
        m = Metrics()
        m.record(EVENT_QUERY)
        m.record(EVENT_DELETE)
        events = m.snapshot()["events"]
        self.assertEqual([e["seq"] for e in events], [1, 2])


class TestExtractionReport(unittest.TestCase):
    """抽取质量指标手算可验证。"""

    GOLD = {"entities": [{"name": "A"}, {"name": "B"}], "relations": [{"src": "A", "tgt": "B"}]}
    PRED = {
        "entities": [{"name": "a"}, {"name": "B"}, {"name": "B"}],
        "relations": [{"src": "A", "tgt": "B"}, {"src": "A", "tgt": "C"}],
    }

    def test_entity_precision_recall_f1(self) -> None:
        report = extraction_report(self.GOLD, self.PRED)
        self.assertEqual(report["entity_precision"], 1.0)
        self.assertEqual(report["entity_recall"], 1.0)
        self.assertEqual(report["entity_f1"], 1.0)

    def test_relation_precision_recall_f1(self) -> None:
        report = extraction_report(self.GOLD, self.PRED)
        self.assertEqual(report["relation_precision"], 0.5)
        self.assertEqual(report["relation_recall"], 1.0)
        self.assertAlmostEqual(report["relation_f1"], 0.666667, places=6)

    def test_coverage_and_duplicate_rate(self) -> None:
        report = extraction_report(self.GOLD, self.PRED)
        self.assertEqual(report["coverage"], 1.0)
        self.assertAlmostEqual(report["duplicate_rate"], 0.333333, places=6)

    def test_empty_gold_zero(self) -> None:
        report = extraction_report({"entities": [], "relations": []}, self.PRED)
        self.assertEqual(report["coverage"], 0.0)

    def test_entity_names_lowercased(self) -> None:
        self.assertEqual(entity_names([{"name": "Star"}, {"name": "star"}]), {"star"})

    def test_relation_keys(self) -> None:
        keys = relation_keys([{"src": "A", "tgt": "b"}, ("x", "Y")])
        self.assertEqual(keys, {("a", "b"), ("x", "y")})


class TestPRAndF1(unittest.TestCase):
    """基础集合口径指标。"""

    def test_precision_recall_overlap(self) -> None:
        p, r = precision_recall({1, 2, 3}, {2, 3, 4})
        self.assertAlmostEqual(p, 2 / 3, places=6)
        self.assertAlmostEqual(r, 2 / 3, places=6)

    def test_empty_prediction_zero(self) -> None:
        self.assertEqual(precision_recall({1, 2}, set()), (0.0, 0.0))

    def test_empty_gold_zero(self) -> None:
        self.assertEqual(precision_recall(set(), {1, 2}), (0.0, 0.0))

    def test_f1_boundaries(self) -> None:
        self.assertEqual(f1_score(0.0, 0.0), 0.0)
        self.assertEqual(f1_score(0.5, 0.5), 0.5)


class TestRetrievalReport(unittest.TestCase):
    """五模式检索对比报告结构。"""

    def test_report_has_per_mode_and_mean(self) -> None:
        runs = [
            {"mode": "naive", "retrieved": 4, "relevant": 2},
            {"mode": "global", "retrieved": 7, "relevant": 3},
        ]
        report = retrieval_report(runs)
        self.assertEqual(set(report.keys()), {"global", "mean", "naive"})
        self.assertEqual(report["naive"]["retrieved"], 4)
        self.assertEqual(report["naive"]["recall"], 0.5)

    def test_mean_recall_precision(self) -> None:
        runs = [{"mode": "a", "retrieved": 2, "relevant": 1}, {"mode": "b", "retrieved": 2, "relevant": 1}]
        report = retrieval_report(runs)
        self.assertAlmostEqual(report["mean"]["recall"], 0.5, places=6)

    def test_empty_runs_mean_zero(self) -> None:
        report = retrieval_report([])
        self.assertEqual(report["mean"], {"recall": 0.0, "precision": 0.0})


class TestConfig(unittest.TestCase):
    """配置默认值与校验口径。"""

    def test_default_values_and_factory(self) -> None:
        c = Config()
        self.assertEqual(c.workspace, "default")
        self.assertEqual(c.chunk_strategy, "fix")
        self.assertEqual((c.chunk_size, c.chunk_overlap), (1200, 100))
        self.assertEqual(c.gleaning, 1)
        self.assertEqual(c.max_async, MAX_ASYNC)
        self.assertEqual(c.role_models, {})
        self.assertEqual(MAX_ASYNC, 4)
        self.assertEqual(default_config().to_dict(), Config().to_dict())

    def test_from_dict_unknown_key(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            Config.from_dict({"nope": 1})
        self.assertEqual(str(ctx.exception), "unknown config key: nope")

    def test_negative_gleaning_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            Config.from_dict({"gleaning": -1})
        self.assertEqual(str(ctx.exception), "gleaning must be non-negative")

    def test_nonpositive_max_async_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            Config.from_dict({"max_async": 0})
        self.assertEqual(str(ctx.exception), "max_async must be positive")

    def test_empty_workspace_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            Config.from_dict({"workspace": "  "})
        self.assertEqual(str(ctx.exception), "workspace must not be empty")

    def test_overlap_ge_size_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            Config.from_dict({"chunk_size": 80, "chunk_overlap": 100})
        self.assertEqual(str(ctx.exception), "overlap must be smaller than chunk_size")

    def test_to_dict_round_trip(self) -> None:
        c = Config(workspace="prod", chunk_size=800, gleaning=2)
        restored = Config.from_dict(c.to_dict())
        self.assertEqual(restored.to_dict(), c.to_dict())

    def test_to_dict_keys_present(self) -> None:
        self.assertEqual(
            sorted(Config().to_dict().keys()),
            ["chunk_overlap", "chunk_size", "chunk_strategy", "entity_types",
             "gleaning", "max_async", "role_models", "workspace"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
