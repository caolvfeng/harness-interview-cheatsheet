# -*- coding: utf-8 -*-
"""prelude_01_first_eval_run —— 第零篇 0.4：一条评测样本的完整生命周期。

展示什么
--------
1. ``EvaluationDataset.from_list`` 装入 4 条固定单轮样本，``evaluate`` 跑默认 4 指标；
2. 逐指标打印每条样本得分与 ``aggregate()`` 聚合均值（mini 规则化近似的确定性输出）；
3. 说明 ``evaluate()`` 默认口径：``raise_exceptions=False``、``token_usage_parser=None``，
   未传 parser 时 ``total_tokens()`` 抛 ``RagasError`` 并打印文案。

对应讲义：第零篇 0.4「一条评测样本的生命周期（sample → dataset → evaluate → result）」。
真实锚点：``src/ragas/evaluation.py``（默认指标 L139-L144、默认参数 L358-L367）；
mini 镜像：``mini_ragas/evaluate.py``、``mini_ragas/result.py``。
口径说明：真实 ragas v0.4.4 是只读源码，本教程未安装未运行；下列分数均为 mini 规则化近似。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import agg_line, default_judge, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import RagasError, evaluate, round6  # noqa: E402
from mini_ragas import config  # noqa: E402


def main() -> None:
    print("prelude_01_first_eval_run — 一条评测样本从数据集到聚合结果的完整生命周期")

    print(section("0.4.1 数据集：4 条固定单轮样本（虚构物流语料）"))
    dataset = make_dataset()
    print(kv("n_samples", len(dataset)))
    print(kv("is_multi_turn", dataset.is_multi_turn()))
    for index, row in enumerate(dataset.to_list()):
        print(kv(f"sample_{index}", {"user_input": row["user_input"], "reference": row["reference"]}))

    print(section("0.4.2 装配默认 4 指标并注入脚本化 judge / 哈希嵌入器"))
    print(kv("default_metrics", list(config.DEFAULT_METRICS)))
    print(kv("raise_exceptions_default", False))
    print(kv("token_usage_parser_default", None))
    result = evaluate(
        dataset,
        judge=default_judge(),
        embeddings=make_embeddings(),
    )

    print(section("0.4.3 逐指标得分（每条样本一个分数，NaN 按失败行口径留空）"))
    for name in sorted(result.scores):
        scores = [round6(s) if s == s else None for s in result.scores[name]]
        print(kv(name, scores))
    print(agg_line(result))

    print(section("0.4.4 token 用量记账：未传 token_usage_parser 时不记录成本"))
    print(kv("cost_recorded", result.cost is not None))
    try:
        result.total_tokens()
    except RagasError as exc:
        print(kv("total_tokens_error", str(exc)))

    print(section("结论"))
    print("- 默认指标为 4 个：answer_relevancy / context_precision / faithfulness / context_recall。")
    print("- 聚合口径：逐指标均值，NaN 失败行被过滤；本案例 faithfulness 聚合 0.625、answer_relevancy 聚合约 0.910667。")
    print("- evaluate 默认 raise_exceptions=False（失败记 NaN）；token_usage_parser=None 时结果不记 token / 成本。")


if __name__ == "__main__":
    main()
