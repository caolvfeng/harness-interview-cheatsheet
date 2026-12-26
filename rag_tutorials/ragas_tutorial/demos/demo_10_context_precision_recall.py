# -*- coding: utf-8 -*-
"""demo_10_context_precision_recall —— 第 10 章：Context Precision 与 Context Recall 的最小可跑示例。

展示什么：
1. ``ContextPrecision(judge=None)`` 退化为 token 重合近似，逐条打印 score / metadata flags / reason；
2. ``ScriptedJudge`` 按脚本指定相关顺序，手算 precision@k 平均并与 mini 结果断言对齐；
3. 无任何相关上下文时 precision 记 NaN（``math.isnan`` 判定）；
4. ``ContextRecall`` 的 ``k/n claims supported`` 理由与 supported/total 元数据；
5. ``evaluate`` 在 4 条共享样本上同时跑两个检索指标并聚合。

对应讲义：第 10 章 §三、§四；真实锚点对照 ``src/ragas/metrics/_context_precision.py``、
``src/ragas/metrics/_context_recall.py``。

口径边界：真实侧 LLM 判定相关性由 gpt-4o-mini 给出；mini 用 ScriptedJudge 脚本优先、
token 重合阈值 0.5 兜底，分数为规则化近似的确定性输出，不代表真实 LLM 判定。
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import DOC_TEXT, kv, make_dataset, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    ContextPrecision,
    ContextRecall,
    ScriptedJudge,
    SingleTurnSample,
    evaluate,
)

#: 本地多上下文样本：3 段 retrieved，其中第 1 段与冷链主题无关，后两段相关。
LOCAL_SAMPLE = {
    "user_input": "华南冷链专线连接哪两座城市？",
    "retrieved_contexts": [
        "云岭生鲜是星舟物流的长期客户。",
        "华南冷链专线连接广州与深圳。",
        "华南冷链专线使用冷藏车厢，温控范围为二到八摄氏度。",
    ],
    "reference_contexts": [DOC_TEXT["doc-b"]],
    "reference": "华南冷链专线连接广州与深圳。",
}


def _precision_at_ranks(flags: list[bool]) -> list[float]:
    """复算 precision@k：每个相关排位 k 处给出 relevant_so_far / k。"""
    precisions: list[float] = []
    relevant_so_far = 0
    for rank, relevant in enumerate(flags, start=1):
        if relevant:
            relevant_so_far += 1
            precisions.append(round(relevant_so_far / rank, 6))
    return precisions


def main() -> None:
    print("demo_10_context_precision_recall — Context Precision / Recall 近似口径")

    print(section("1. 无 judge：token 重合近似标注相关性"))
    sample = SingleTurnSample(**LOCAL_SAMPLE)
    result = ContextPrecision().score(sample)
    print(kv("score", result.score))
    print(kv("flags", result.metadata["flags"]))
    print(kv("reason", result.reason))

    print(section("2. ScriptedJudge 指定 flags 顺序：irrelevant / relevant / relevant"))
    judge = ScriptedJudge({
        ("context_precision", "0"): ["irrelevant"],
        ("context_precision", "1"): ["relevant"],
        ("context_precision", "2"): ["relevant"],
    })
    judged = ContextPrecision(judge=judge).score(sample)
    flags = judged.metadata["flags"]
    precisions = _precision_at_ranks(flags)
    hand = (1 / 2 + 2 / 3) / 2  # precision@2=1/2，precision@3=2/3，平均
    print(kv("flags", flags))
    print(kv("precision_at_ranks", precisions))
    print(kv("hand_avg", round(hand, 6)))
    print(kv("mini_score", judged.score))
    assert abs(judged.score - hand) < 1e-6, f"precision 与手算不符: {judged.score} vs {hand}"
    print(kv("assert", "ContextPrecision 分数与手算 precision@k 平均一致"))

    print(section("3. 没有相关上下文：score 为 NaN，reason=no relevant context"))
    nan_sample = SingleTurnSample(
        user_input="星舟科技提供什么设备？",
        retrieved_contexts=[
            "云岭生鲜签订年度配送合同。",
            "自动分拣线每天处理十二万件包裹。",
        ],
        reference_contexts=[DOC_TEXT["doc-c"]],
    )
    nan_judge = ScriptedJudge({
        ("context_precision", "0"): ["irrelevant"],
        ("context_precision", "1"): ["irrelevant"],
    })
    nan_result = ContextPrecision(judge=nan_judge).score(nan_sample)
    print(kv("score", nan_result.score))
    print(kv("is_nan", math.isnan(nan_result.score)))
    print(kv("reason", nan_result.reason))

    print(section("4. ContextRecall：reference claim 被上下文支持的比例"))
    recall_full = ContextRecall().score(sample)
    print(kv("full", {"score": recall_full.score, "metadata": recall_full.metadata,
                      "reason": recall_full.reason}))
    partial_sample = SingleTurnSample(
        user_input="冷链专线与分拣线分别是什么？",
        retrieved_contexts=[DOC_TEXT["doc-b"]],
        reference="华南冷链专线连接广州与深圳。星舟科技供应分拣线设备。",
    )
    recall_partial = ContextRecall().score(partial_sample)
    print(kv("partial", {"score": recall_partial.score, "metadata": recall_partial.metadata,
                         "reason": recall_partial.reason}))

    print(section("5. evaluate：4 条共享样本同时跑 precision + recall"))
    result = evaluate(make_dataset(), metrics=["context_precision", "context_recall"])
    aggregate = {k: round(v, 6) for k, v in result.aggregate().items()}
    print(kv("aggregate", aggregate))
    print(kv("scores", result.scores))

    print(section("结论"))
    print("- Precision 看相关上下文的排位靠前程度（precision@k 平均）；Recall 看 reference claim 被上下文覆盖的比例。")
    print("- 无相关上下文时 precision 记 NaN 而不是 0；Recall 缺失 claim 记 fn 但不返回 NaN。")
    print("- judge 缺省时 mini 用 token 重合阈值 0.5 兜底；真实侧由 LLM 逐段判定相关性。")


if __name__ == "__main__":
    main()
