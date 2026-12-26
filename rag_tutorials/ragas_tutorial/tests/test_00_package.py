# -*- coding: utf-8 -*-
"""test_00_package.py —— 包导出 / config 默认常量 / result 结果模型 / graph / transforms / synthesizers。

覆盖模块：``__init__.py``、``config.py``、``result.py``、``graph.py``、
``transforms.py``、``synthesizers.py``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

import mini_ragas  # noqa: E402
from mini_ragas import (  # noqa: E402
    ERROR_REGISTRY,
    EvaluationDataset,
    EvaluationResult,
    MetricResult,
    NodeType,
)
from mini_ragas import config  # noqa: E402
from mini_ragas.graph import KnowledgeGraph, Node, Relationship  # noqa: E402
from mini_ragas.result import aggregate, filter_valid, process  # noqa: E402
from mini_ragas.synthesizers import (  # noqa: E402
    BaseSynthesizer,
    MultiHopAbstractQuerySynthesizer,
    MultiHopSpecificQuerySynthesizer,
    QueryLength,
    QueryStyle,
    Scenario,
    SingleHopSpecificQuerySynthesizer,
    Testset,
    TestsetSize,
    generate_testset,
)
from mini_ragas.transforms import (  # noqa: E402
    HeadlineSplitter,
    HeadlinesExtractor,
    JaccardSimilarityBuilder,
    KeyphrasesExtractor,
    NERExtractor,
    OverlapScoreBuilder,
    Parallel,
    SummaryExtractor,
    ThemesExtractor,
    TitleExtractor,
    apply_transforms,
)


class TestPackageExports(unittest.TestCase):
    """包级导出与版本口径。"""

    def test_version(self) -> None:
        self.assertEqual(mini_ragas.__version__, "0.1.0")

    def test_all_is_list_and_count(self) -> None:
        self.assertIsInstance(mini_ragas.__all__, list)
        self.assertEqual(len(mini_ragas.__all__), 105)

    def test_all_entries_unique(self) -> None:
        self.assertEqual(len(set(mini_ragas.__all__)), len(mini_ragas.__all__))

    def test_all_exportables_resolve(self) -> None:
        for name in mini_ragas.__all__:
            with self.subTest(name=name):
                self.assertTrue(hasattr(mini_ragas, name), f"missing export {name}")
                self.assertIsNotNone(getattr(mini_ragas, name))

    def test_error_registry_size(self) -> None:
        self.assertEqual(len(ERROR_REGISTRY), 9)

    def test_core_symbols_present(self) -> None:
        for name in ("EvaluationDataset", "evaluate", "ScriptedJudge", "HashEmbedding"):
            self.assertIn(name, mini_ragas.__all__)


class TestConfigConstants(unittest.TestCase):
    """config.py 全局默认口径（对齐真实侧 v0.4.4）。"""

    def test_baseline_tags(self) -> None:
        self.assertEqual(config.REAL_BASELINE_VERSION, "0.4.4")
        self.assertEqual(
            config.REAL_BASELINE_COMMIT,
            "8c63f10d500c44efbf24fdb9e2920de2104c321c",
        )

    def test_executor_defaults(self) -> None:
        self.assertEqual(config.DEFAULT_TIMEOUT, 180)
        self.assertEqual(config.DEFAULT_MAX_RETRIES, 10)
        self.assertEqual(config.DEFAULT_MAX_WAIT, 60)
        self.assertEqual(config.DEFAULT_MAX_WORKERS, 16)
        self.assertEqual(config.DEFAULT_SEED, 42)

    def test_metric_defaults(self) -> None:
        self.assertEqual(config.DEFAULT_STRICTNESS, 3)
        self.assertEqual(config.DEFAULT_WEIGHTS, (0.75, 0.25))
        self.assertEqual(config.DEFAULT_OVERLAP_THRESHOLD, 0.5)
        self.assertEqual(config.MIN_ENTITY_CHARS, 2)
        self.assertEqual(config.DEFAULT_NUM_PERSONAS, 3)
        self.assertEqual(config.DEFAULT_EMBEDDING_DIM, 32)

    def test_default_metrics_order(self) -> None:
        self.assertEqual(
            list(config.DEFAULT_METRICS),
            [
                "answer_relevancy",
                "context_precision",
                "faithfulness",
                "context_recall",
            ],
        )

    def test_valid_columns(self) -> None:
        self.assertEqual(
            config.VALID_COLUMNS,
            (
                "user_input",
                "retrieved_contexts",
                "reference_contexts",
                "response",
                "reference",
                "rubric",
            ),
        )

    def test_v1_column_map(self) -> None:
        self.assertEqual(
            config.REQUIRED_COLS_V1,
            {
                "question": "user_input",
                "contexts": "retrieved_contexts",
                "answer": "response",
                "ground_truth": "reference",
            },
        )


class TestResultModel(unittest.TestCase):
    """result.py：MetricResult / EvaluationResult / process / aggregate / filter_valid。"""

    def test_metric_result_to_dict(self) -> None:
        result = MetricResult(name="faithfulness", score=0.5, reason="r", tokens_out=3)
        self.assertEqual(
            result.to_dict(),
            {"name": "faithfulness", "score": 0.5, "reason": "r", "tokens_out": 3,
             "metadata": {}},
        )

    def test_evaluation_result_aggregate_filters_nan(self) -> None:
        er = EvaluationResult(scores={"faithfulness": [1.0, float("nan"), 0.5]})
        self.assertAlmostEqual(er.aggregate()["faithfulness"], 0.75, places=6)

    def test_evaluation_result_per_sample(self) -> None:
        er = EvaluationResult(
            scores={"a": [0.1, 0.2], "b": [0.3, 0.4]},
        )
        self.assertEqual(er.per_sample(1), {"a": 0.2, "b": 0.4})

    def test_total_tokens_raises_without_cost(self) -> None:
        er = EvaluationResult(scores={"a": [0.1]}, cost=None)
        with self.assertRaises(mini_ragas.RagasError) as ctx:
            er.total_tokens()
        self.assertIn("token usage is not recorded", str(ctx.exception))

    def test_process_assembles_scores(self) -> None:
        r1 = [MetricResult(name="m", score=0.3), MetricResult(name="m", score=0.7)]
        er = process([r1], dataset=None)
        self.assertEqual(er.scores, {"m": [0.3, 0.7]})

    def test_aggregate_and_filter_valid(self) -> None:
        self.assertAlmostEqual(aggregate([1.0, 3.0]), 2.0, places=6)
        self.assertTrue(filter_valid([1.0, None, float("nan"), 2.0]) == [1.0, 2.0])
        self.assertTrue(filter_valid([float("nan")]) == [])

    def test_empty_aggregate_is_nan(self) -> None:
        import math
        self.assertTrue(math.isnan(aggregate([])))


class TestGraphModel(unittest.TestCase):
    """graph.py：Node / Relationship / KnowledgeGraph 口径。"""

    def test_node_type_values(self) -> None:
        self.assertEqual(NodeType.UNKNOWN.value, "")
        self.assertEqual(NodeType.DOCUMENT.value, "document")
        self.assertEqual(NodeType.ENTITY.value, "entity")

    def test_node_defaults(self) -> None:
        node = Node(title="doc-a")
        self.assertIs(node.type, NodeType.UNKNOWN)
        self.assertEqual(node.properties, {})
        self.assertIsNone(node.embedding)

    def test_relationship_defaults(self) -> None:
        rel = Relationship(source="a", target="b")
        self.assertEqual(rel.similarity, 1.0)
        self.assertFalse(rel.bidirectional)
        self.assertEqual(rel.properties, {})

    def test_add_node_merges_properties(self) -> None:
        kg = KnowledgeGraph()
        kg.add_node(Node(title="x", properties={"a": "1"}))
        kg.add_node(Node(title="x", properties={"b": "2"}))
        self.assertEqual(len(kg), 1)
        self.assertEqual(kg.get_node("x").properties, {"a": "1", "b": "2"})

    def test_add_edge_autocreates_nodes(self) -> None:
        kg = KnowledgeGraph()
        kg.add_edge(Relationship(source="s", target="t"))
        self.assertEqual(len(kg), 2)
        self.assertEqual(len(kg.edges()), 1)

    def test_neighbors_include_both_directions(self) -> None:
        kg = KnowledgeGraph()
        kg.add_edge(Relationship(source="a", target="b"))
        kg.add_edge(Relationship(source="c", target="a"))
        titles = {n.title for n in kg.neighbors("a")}
        self.assertEqual(titles, {"b", "c"})

    def test_from_documents_counts(self) -> None:
        kg = KnowledgeGraph.from_documents([
            {"doc_id": "doc-a", "text": "冷链专线", "entities": ["专线A", "专线B"]},
            {"doc_id": "doc-b", "text": "调度系统", "entities": ["专线A", "系统X"]},
        ])
        # 2 文档 + 3 个去重实体
        self.assertEqual(len(kg), 5)
        self.assertEqual(len(kg.edges()), 4)

    def test_save_load_roundtrip(self) -> None:
        import tempfile
        kg = KnowledgeGraph.from_documents([
            {"doc_id": "d1", "text": "星舟物流", "entities": ["星舟物流"]},
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kg.json"
            kg.save(str(path))
            loaded = KnowledgeGraph.load(str(path))
            self.assertEqual(len(loaded), len(kg))
            self.assertEqual(len(loaded.edges()), len(kg.edges()))


class TestTransforms(unittest.TestCase):
    """transforms.py：各抽取器写入的属性键与 Parallel / apply_transforms。"""

    def _kg(self) -> KnowledgeGraph:
        return KnowledgeGraph.from_documents([
            {"doc_id": "d1", "text": "冷链专线连接广州。冷藏车厢由专线调度。",
             "entities": ["冷链专线"], "themes": ["冷链"]},
        ])

    def test_headline_splitter_writes_headlines(self) -> None:
        kg = self._kg()
        HeadlineSplitter()(kg)
        self.assertEqual(kg.get_node("d1").properties["headlines"],
                         ["冷链专线连接广州。冷藏车厢由专线调度。"])

    def test_summary_extractor_first_sentence(self) -> None:
        kg = self._kg()
        SummaryExtractor()(kg)
        self.assertEqual(
            kg.get_node("d1").properties["summary"],
            "冷链专线连接广州",
        )

    def test_headlines_extractor_keeps_headlines(self) -> None:
        kg = self._kg()
        HeadlineSplitter()(kg)
        HeadlinesExtractor()(kg)
        self.assertIn("headlines", kg.get_node("d1").properties)

    def test_title_extractor_writes_title(self) -> None:
        kg = self._kg()
        TitleExtractor()(kg)
        self.assertIn("title", kg.get_node("d1").properties)

    def test_keyphrases_dedup_order(self) -> None:
        kg = self._kg()
        KeyphrasesExtractor()(kg)
        phrases = kg.get_node("d1").properties["keyphrases"]
        self.assertEqual(len(phrases), len(set(phrases)))

    def test_ner_preserves_existing_entities(self) -> None:
        kg = self._kg()
        NERExtractor()(kg)
        self.assertEqual(kg.get_node("d1").properties["entities"], ["冷链专线"])

    def test_themes_extractor_top3(self) -> None:
        kg = self._kg()
        KeyphrasesExtractor()(kg)
        ThemesExtractor()(kg)
        self.assertLessEqual(len(kg.get_node("d1").properties["themes"]), 3)

    def test_parallel_runs_children_in_order(self) -> None:
        kg = self._kg()
        Parallel([SummaryExtractor(), KeyphrasesExtractor()])(kg)
        self.assertIn("summary", kg.get_node("d1").properties)
        self.assertIn("keyphrases", kg.get_node("d1").properties)

    def test_apply_transforms_returns_same_kg(self) -> None:
        kg = self._kg()
        self.assertIs(apply_transforms(kg, [SummaryExtractor()]), kg)

    def test_jaccard_similarity_builder(self) -> None:
        kg = self._kg()
        JaccardSimilarityBuilder()(kg)
        rel = kg.edges()[0]
        self.assertIsInstance(rel.similarity, float)
    def test_overlap_score_builder(self) -> None:
        kg = self._kg()
        OverlapScoreBuilder()(kg)
        rel = kg.edges()[0]
        self.assertIn("overlap", rel.properties)


class TestSynthesizers(unittest.TestCase):
    """synthesizers.py：合成器名称、Testset 与 generate_testset 口径。"""

    def test_default_synthesizer_name_snake(self) -> None:
        synth = BaseSynthesizer()
        synth.__post_init__()
        self.assertEqual(synth.name, "base_synthesizer")

    def test_concrete_synthesizer_names(self) -> None:
        self.assertEqual(
            SingleHopSpecificQuerySynthesizer().name,
            "single_hop_specific_query_synthesizer",
        )
        self.assertEqual(
            MultiHopAbstractQuerySynthesizer().name,
            "multi_hop_abstract_query_synthesizer",
        )
        self.assertEqual(
            MultiHopSpecificQuerySynthesizer().name,
            "multi_hop_specific_query_synthesizer",
        )

    def test_scenario_enum_values(self) -> None:
        self.assertEqual(Scenario.SINGLE_HOP_SPECIFIC.value, "single_hop_specific")
        self.assertEqual(Scenario.MULTI_HOP_ABSTRACT.value, "multi_hop_abstract")
        self.assertEqual(Scenario.MULTI_HOP_SPECIFIC.value, "multi_hop_specific")
        self.assertEqual(QueryLength.SHORT.value, "short")
        self.assertEqual(QueryStyle.SPECIFIC.value, "specific")
        self.assertEqual(QueryStyle.ABSTRACT.value, "abstract")
        self.assertEqual(TestsetSize.SMALL, 10)
        self.assertEqual(TestsetSize.LARGE, 100)

    def _kg(self) -> KnowledgeGraph:
        return KnowledgeGraph.from_documents([
            {"doc_id": "d1", "text": "星舟物流运营冷链专线。冷藏车厢由专线调度。",
             "entities": ["星舟物流", "冷链专线"], "themes": ["冷链"]},
        ])

    def test_generate_testset_count_and_personas(self) -> None:
        testset = generate_testset(self._kg(), testset_size=6, num_personas=3)
        self.assertEqual(len(testset), 6)
        self.assertIsInstance(testset, Testset)
        personas = {s.persona_name for s in testset.samples}
        self.assertEqual(personas, {"persona-1", "persona-2", "persona-3"})

    def test_testset_to_list(self) -> None:
        testset = generate_testset(self._kg(), testset_size=2)
        rows = testset.to_list()
        self.assertEqual(len(rows), 2)
        self.assertIn("user_input", rows[0])

    def test_empty_kg_raises_by_default(self) -> None:
        empty = KnowledgeGraph()
        with self.assertRaises(mini_ragas.SynthesizerError) as ctx:
            generate_testset(empty, testset_size=3)
        self.assertIn("no synthesizable candidates", str(ctx.exception))

    def test_empty_kg_swallow_when_flag_false(self) -> None:
        empty = KnowledgeGraph()
        testset = generate_testset(empty, testset_size=3, raise_exceptions=False)
        self.assertEqual(len(testset), 0)

    def test_nonpositive_size_raises(self) -> None:
        with self.assertRaises(mini_ragas.ValidationError):
            generate_testset(self._kg(), testset_size=0)

    def test_nonpositive_personas_raises(self) -> None:
        with self.assertRaises(mini_ragas.ValidationError):
            generate_testset(self._kg(), testset_size=2, num_personas=0)

    def test_unknown_scenario_raises(self) -> None:
        with self.assertRaises(mini_ragas.SynthesizerError) as ctx:
            generate_testset(self._kg(), testset_size=2,
                             distributions={"no_such_scenario": 1.0})
        self.assertIn("unknown scenario", str(ctx.exception))

    def test_query_length_default_medium(self) -> None:
        testset = generate_testset(self._kg(), testset_size=2)
        self.assertEqual(testset.samples[0].query_length, "medium")


if __name__ == "__main__":
    unittest.main()
