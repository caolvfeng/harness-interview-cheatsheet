# -*- coding: utf-8 -*-
"""demo_03_result_model —— 第 3 章：MetricResult / EvaluationResult 字段、聚合与 NaN 口径。

展示什么
--------
1. 单条指标结果 ``MetricResult`` 字段；``evaluate`` 产物 ``EvaluationResult`` 的
   aggregate / per_sample / binary_columns / to_dict；
2. 手工构造含 NaN 的结果，验证聚合过滤 NaN 与 ``filter_valid``；
3. 无 ``token_usage_parser`` 时 ``total_tokens()`` 抛 ``RagasError``；有 parser 时成本槽位存在。

对应讲义：第 3 章「结果模型与 Judge 配置（LLM / Embedding / Prompt / Cost / Cache）」。
真实锚点：``src/ragas/metrics/result.py``（MetricResult L11-L39）、
``src/ragas/dataset_schema.py``（EvaluationResult L411-L434、total_tokens L498-L519）；
mini 镜像：``mini_ragas/result.py``。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import agg_line, default_judge, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    EvaluationResult,
    MetricResult,
    RagasError,
    TokenUsage,
    evaluate,
    filter_valid,
    round6,
)


def _rounded(agg: dict) -> dict:
    return {name: (None if value != value else round6(value)) for name, value in sorted(agg.items())}


def main() -> None:
    print("demo_03_result_model — 结果模型字段、聚合均值与 NaN / token 记账口径")

    print(section("3.1 MetricResult 字段（单条样本 × 单指标）"))
    metric_result = MetricResult(
        name="faithfulness",
        score=0.5,
        reason="1/2 claims supported by contexts",
        tokens_out=12,
        metadata={"supported_claims": ["温控范围为二到八摄氏度"]},
    )
    print(kv("metric_result", metric_result.to_dict()))

    print(section("3.2 evaluate 实跑：数据集级 EvaluationResult"))
    dataset = make_dataset()
    result = evaluate(dataset, judge=default_judge(), embeddings=make_embeddings())
    result.run_id = "demo-run"
    print(kv("n_samples", len(dataset)))
    print(kv("binary_columns", result.binary_columns))
    print(kv("aggregate", _rounded(result.aggregate())))
    print(kv("per_sample_2", _rounded(result.per_sample(2))))
    to_dict = result.to_dict()
    to_dict["aggregate"] = _rounded(to_dict["aggregate"])
    print(kv("to_dict", to_dict))
    print(agg_line(result))

    print(section("3.3 手工构造含 NaN 的结果：聚合过滤 NaN，空序列返回 NaN"))
    manual = EvaluationResult(scores={
        "faithfulness": [1.0, 0.5, float("nan")],
        "context_recall": [1.0, float("nan"), 1.0],
    })
    print(kv("manual_aggregate", _rounded(manual.aggregate())))
    print(kv("filter_valid_faithfulness", filter_valid(manual.scores["faithfulness"])))
    print(kv("all_nan_aggregate", _rounded(
        EvaluationResult(scores={"x": [float("nan"), float("nan")]}).aggregate()
    )))

    print(section("3.4 token 用量：无 parser 抛 RagasError；有 parser 时成本槽位存在"))
    no_parser = evaluate(dataset, judge=default_judge(), embeddings=make_embeddings())
    print(kv("cost_recorded_without_parser", no_parser.cost is not None))
    try:
        no_parser.total_tokens()
    except RagasError as exc:
        print(kv("total_tokens_error", str(exc)))
    with_parser = evaluate(
        dataset,
        judge=default_judge(),
        embeddings=make_embeddings(),
        token_usage_parser=lambda raw: TokenUsage(10, 5, model="mini-scripted"),
    )
    print(kv("cost_recorded_with_parser", with_parser.cost is not None))
    # mini 教学口径：evaluate 不回填 parser 解析出的具体用量（evaluate.py L203-L204）；
    # 这里直接挂一条教学成本，演示 total_tokens() = input + output = 10 + 5 = 15。
    with_parser.cost = TokenUsage(10, 5, model="mini-scripted")
    print(kv("total_tokens", with_parser.total_tokens()))
    print(kv("cost_dict", with_parser.cost.to_dict()))

    print(section("结论"))
    print("- EvaluationResult.scores 按指标名对齐数据集样本顺序；aggregate 逐指标均值，NaN 失败行被过滤。")
    print("- per_sample(i) 取第 i 条样本在各指标上的得分；binary_columns 列出 binary 输出类型指标。")
    print("- 未传 token_usage_parser 时 cost 为 None，total_tokens() 抛 RagasError；成本明细口径见 evaluate.py。")


if __name__ == "__main__":
    main()
