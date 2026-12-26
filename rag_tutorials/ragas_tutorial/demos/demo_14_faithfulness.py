# -*- coding: utf-8 -*-
"""demo_14_faithfulness —— 第 14 章：Faithfulness 拆 claim、对证据、算支持率。

展示什么：
1. ``Faithfulness()`` 对 4 条共享样本的分数（1.0 / 1.0 / 0.5 / 0.0）与 supported / unsupported claims；
2. response 为空串时拆不出 claim，score 记 NaN（不是 0 分）；
3. 阈值敏感性：同一批样本在 threshold=0.3 与 threshold=0.8 下的支持率差异；
4. ``evaluate`` 批量跑 faithfulness 的聚合（0.625）与 Markdown 报告前 6 行。

对应讲义：第 14 章 §三、§四；真实锚点对照 ``src/ragas/metrics/_faithfulness.py``。

口径边界：Faithfulness 不接收 reference（P2-13），只比对 response claim 与 retrieved_contexts；
mini 按句读拆 claim、token 重合 ≥ 阈值判支持，真实侧由 LLM 逐条判定 claim 是否被上下文蕴含。
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import kv, make_dataset, section  # noqa: E402
from mini_ragas import Faithfulness, SingleTurnSample, evaluate, to_markdown  # noqa: E402


def main() -> None:
    print("demo_14_faithfulness — 回答 claim 对检索上下文的支持率")

    print(section("1. 4 条共享样本：score + supported / unsupported claims"))
    dataset = make_dataset()
    metric = Faithfulness()
    for index, sample in enumerate(dataset.samples):
        result = metric.score(sample)
        print(kv(f"sample_{index}", {
            "score": result.score,
            "supported_claims": result.metadata["supported_claims"],
            "unsupported_claims": result.metadata["unsupported_claims"],
            "reason": result.reason,
        }))

    print(section("2. 空回答：拆不出 claim，score 为 NaN"))
    empty = SingleTurnSample(
        user_input="智能调度系统由哪个部门运维？",
        retrieved_contexts=[dataset.samples[3].retrieved_contexts[0]],
        response="",
    )
    empty_result = Faithfulness().score(empty)
    print(kv("score", empty_result.score))
    print(kv("is_nan", math.isnan(empty_result.score)))
    print(kv("reason", empty_result.reason))

    print(section("3. 阈值敏感性：threshold=0.3 vs threshold=0.8"))
    for threshold in (0.3, 0.8):
        scores = [Faithfulness(threshold=threshold).score(sample).score for sample in dataset.samples]
        print(kv(f"threshold_{threshold}", scores))

    print(section("4. evaluate：批量聚合与 Markdown 报告"))
    result = evaluate(dataset, metrics=["faithfulness"])
    aggregate = {k: round(v, 6) for k, v in result.aggregate().items()}
    print(kv("aggregate", aggregate))
    lines = to_markdown(result).splitlines()
    for line in lines[:6]:
        print(line)

    print(section("结论"))
    print("- Faithfulness = 被上下文支持的 claim 数 / 全部 claim 数；无 reference 真值参与。")
    print("- 空回答拆不出 claim 记 NaN，聚合时按 NaN 过滤，不会被当成 0 分稀释。")
    print("- 支持判定阈值越低，边界 claim 越容易被判支持；阈值口径需在讲义与报告里固定。")


if __name__ == "__main__":
    main()
