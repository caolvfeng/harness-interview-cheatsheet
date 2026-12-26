"""mini_ragas：RAGAS v0.4.4 的纯 Python、零第三方依赖教学镜像。

教程定位见 ``_work/CORPUS.md``：真实侧 ``vibrantlabsai/ragas`` v0.4.4
只读不跑，所有 demo / 快照 / 测试只围绕本包的 21 个模块运行。指标为规则化
近似，不代表真实 LLM 判定；门禁 / 反馈闭环为教学补充（真实仓库无内置门禁）。
"""

from __future__ import annotations

from . import config
from .cache import FileCache, InMemoryCache, cacher
from .errors import (
    CacheKeyError,
    ERROR_REGISTRY,
    EvaluatorTimeoutError,
    GateError,
    JudgeScriptExhausted,
    MetricExecutionError,
    MissingColumnError,
    RagasError,
    SynthesizerError,
    ValidationError,
    error_from_dict,
)
from .executor import Executor, RunConfig
from .evaluate import aevaluate, evaluate, resolve_metric
from .feedback import append_to_dataset, bad_cases, bad_cases_to_samples
from .gate import (
    DEFAULT_THRESHOLDS,
    Baseline,
    ComparisonResult,
    GateReport,
    check_gate,
    compare_runs,
)
from .graph import KnowledgeGraph, Node, NodeType, Relationship
from .judge import HashEmbedding, ScriptedJudge, TokenUsage, cosine
from .metrics_base import Metric, MetricOutputType, MetricType, MultiTurnMetric, SingleTurnMetric
from .metrics_custom import AspectCritic, DiscreteMetric, RubricsScore
from .metrics_generation import (
    AnswerCorrectness,
    AnswerRelevancy,
    Faithfulness,
)
from .metrics_multiturn import (
    GoalAccuracy,
    TopicAdherence,
    ToolCallAccuracy,
    ToolCallF1,
)
from .metrics_retrieval import (
    ContextEntityRecall,
    ContextPrecision,
    ContextRecall,
    NoiseSensitivity,
)
from .report import cluster_failures, slice_scores, to_markdown
from .result import EvaluationResult, MetricResult, aggregate, filter_valid, process
from .schema import (
    AIMessage,
    EvaluationDataset,
    HumanMessage,
    Message,
    MultiTurnSample,
    Sample,
    SingleTurnSample,
    ToolMessage,
    convert_v1_to_v2,
)
from .synthesizers import (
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
from .transforms import (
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
    Transform,
    apply_transforms,
)
from .utils import (
    camel_to_snake,
    entity_set,
    f1_score,
    is_nan,
    mean,
    round6,
    split_claims,
    split_sentences,
    stable_hash,
    token_overlap_ratio,
    tokenize,
)

__version__ = config.__version__

__all__ = [
    # errors
    "RagasError",
    "ValidationError",
    "MissingColumnError",
    "MetricExecutionError",
    "EvaluatorTimeoutError",
    "JudgeScriptExhausted",
    "GateError",
    "SynthesizerError",
    "CacheKeyError",
    "ERROR_REGISTRY",
    "error_from_dict",
    # schema
    "HumanMessage",
    "AIMessage",
    "ToolMessage",
    "Message",
    "SingleTurnSample",
    "MultiTurnSample",
    "Sample",
    "EvaluationDataset",
    "convert_v1_to_v2",
    # judge
    "TokenUsage",
    "ScriptedJudge",
    "HashEmbedding",
    "cosine",
    # result
    "MetricResult",
    "EvaluationResult",
    "process",
    "aggregate",
    "filter_valid",
    # graph
    "NodeType",
    "Node",
    "Relationship",
    "KnowledgeGraph",
    # transforms
    "Transform",
    "Parallel",
    "HeadlineSplitter",
    "HeadlinesExtractor",
    "SummaryExtractor",
    "TitleExtractor",
    "KeyphrasesExtractor",
    "NERExtractor",
    "ThemesExtractor",
    "JaccardSimilarityBuilder",
    "OverlapScoreBuilder",
    "apply_transforms",
    # synthesizers
    "QueryLength",
    "QueryStyle",
    "TestsetSize",
    "Scenario",
    "BaseSynthesizer",
    "SingleHopSpecificQuerySynthesizer",
    "MultiHopAbstractQuerySynthesizer",
    "MultiHopSpecificQuerySynthesizer",
    "Testset",
    "generate_testset",
    # metrics base
    "MetricOutputType",
    "MetricType",
    "Metric",
    "SingleTurnMetric",
    "MultiTurnMetric",
    # retrieval metrics
    "ContextPrecision",
    "ContextRecall",
    "ContextEntityRecall",
    "NoiseSensitivity",
    # generation metrics
    "Faithfulness",
    "AnswerRelevancy",
    "AnswerCorrectness",
    # custom metrics
    "DiscreteMetric",
    "AspectCritic",
    "RubricsScore",
    # multiturn metrics
    "TopicAdherence",
    "ToolCallAccuracy",
    "ToolCallF1",
    "GoalAccuracy",
    # executor / cache
    "RunConfig",
    "Executor",
    "InMemoryCache",
    "FileCache",
    "cacher",
    # evaluate
    "evaluate",
    "aevaluate",
    "resolve_metric",
    # report / gate / feedback
    "slice_scores",
    "cluster_failures",
    "to_markdown",
    "Baseline",
    "ComparisonResult",
    "GateReport",
    "compare_runs",
    "check_gate",
    "DEFAULT_THRESHOLDS",
    "bad_cases",
    "bad_cases_to_samples",
    "append_to_dataset",
    # utils
    "is_nan",
    "camel_to_snake",
    "stable_hash",
    "tokenize",
    "entity_set",
    "split_sentences",
    "split_claims",
    "token_overlap_ratio",
    "mean",
    "f1_score",
    "round6",
]
