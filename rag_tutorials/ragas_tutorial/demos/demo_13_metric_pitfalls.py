# -*- coding: utf-8 -*-
"""demo_13_metric_pitfalls —— 第 13 章：指标陷阱（judge 不稳 / 分块粒度 / 重复上下文 / 脚本耗尽）。

展示什么：
1. judge 不稳：同一批样本用两个脚本化 judge（全 relevant / 仅末段 relevant），ContextPrecision 分数差；
2. 分块粒度：同一 reference 对应 1 块整文 vs 拆 2 块只取回 top-1，ContextRecall 变化；
3. 重复上下文：同一段 context 复制 3 份，flags 全 relevant 使 precision=1.0，但内容重复率高；
4. judge 脚本耗尽：``ScriptedJudge([])`` 下 ContextPrecision 抛 JudgeScriptExhausted，
   ``evaluate(raise_exceptions=False)`` 将该批失败行记 NaN。

对应讲义：第 13 章 §三、§四；真实锚点对照 ``src/ragas/evaluation.py``（失败降级 P3-1）、
``src/ragas/metrics/_context_precision.py``。

口径边界：mini 分数为规则化近似；judge 不稳在真实侧表现为 LLM 判定抖动，需多轮采样或固定
judge 版本来控制，而不是调阈值。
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

#: 本地对照样本：1 段相关冷链上下文 + 2 段无关上下文。
MIXED = SingleTurnSample(
    user_input="冷链专线连接哪两座城市？",
    retrieved_contexts=[
        DOC_TEXT["doc-b"],
        "云岭生鲜签订年度配送合同。",
        "自动分拣线每天处理十二万件包裹。",
    ],
    reference_contexts=[DOC_TEXT["doc-b"]],
)

#: 分块粒度对照用 reference（两个 claim，分属两块）。
CHUNK_REFERENCE = "冷链专线连接广州与深圳。冷藏车厢温控二到八摄氏度。"


def _relevant_judge(count: int) -> ScriptedJudge:
    return ScriptedJudge({
        ("context_precision", str(i)): ["relevant"] for i in range(count)
    })


def main() -> None:
    print("demo_13_metric_pitfalls — 指标口径陷阱对照")

    print(section("1. 陷阱一：judge 不稳，同一批样本分数随脚本口径摆动"))
    good = _relevant_judge(3)
    bad = ScriptedJudge({
        ("context_precision", "0"): ["irrelevant"],
        ("context_precision", "1"): ["irrelevant"],
        ("context_precision", "2"): ["relevant"],
    })
    good_score = ContextPrecision(judge=good).score(MIXED).score
    bad_score = ContextPrecision(judge=bad).score(MIXED).score
    print(kv("good_judge", good_score))
    print(kv("bad_judge", bad_score))
    print(kv("score_gap", round(good_score - bad_score, 6)))

    print(section("2. 陷阱二：分块粒度影响 ContextRecall"))
    one_chunk = SingleTurnSample(
        user_input="冷链专线与温控是怎样的？",
        retrieved_contexts=[DOC_TEXT["doc-b"]],
        reference=CHUNK_REFERENCE,
    )
    two_chunk_top1 = SingleTurnSample(
        user_input="冷链专线与温控是怎样的？",
        retrieved_contexts=["星舟物流开通了华南冷链专线，连接广州与深圳。"],
        reference=CHUNK_REFERENCE,
    )
    one = ContextRecall().score(one_chunk)
    two = ContextRecall().score(two_chunk_top1)
    print(kv("one_chunk", {"score": one.score, "metadata": one.metadata}))
    print(kv("two_chunk_top1", {"score": two.score, "metadata": two.metadata}))
    print(kv("score_drop", round(one.score - two.score, 6)))

    print(section("3. 陷阱三：重复上下文把 precision 撑高（内容重复 ≠ 信息增量）"))
    dup_context = DOC_TEXT["doc-b"]
    duplicated = SingleTurnSample(
        user_input="冷链专线连接哪两座城市？",
        retrieved_contexts=[dup_context, dup_context, dup_context],
        reference_contexts=[dup_context],
    )
    dup_judge = _relevant_judge(3)
    dup_result = ContextPrecision(judge=dup_judge).score(duplicated)
    total = 3
    unique = len({dup_context})
    dup_rate = round(1 - unique / total, 6)
    print(kv("precision", dup_result.score))
    print(kv("flags", dup_result.metadata["flags"]))
    print(kv("duplicate_rate", dup_rate))
    print(kv("note", "precision=1.0 但 3 段内容完全相同，去重后信息增量为 1 段"))

    print(section("4. 陷阱四：judge 脚本耗尽，失败行记 NaN 而不是抛错中断"))
    exhausted = evaluate(
        make_dataset(),
        metrics=["context_precision"],
        judge=ScriptedJudge([]),
        raise_exceptions=False,
    )
    scores = exhausted.scores["context_precision"]
    print(kv("scores", scores))
    print(kv("all_nan", all(math.isnan(s) for s in scores)))
    print(kv("is_nan", [math.isnan(s) for s in scores]))

    print(section("结论"))
    print("- judge 抖动会直接改变 precision/相关性标注，评测需固定 judge 版本并保留判定记录。")
    print("- 分块粒度决定 claim 落在哪一块；top-k 回收不足时，召回随块变细而下降。")
    print("- 重复上下文不提供新信息，precision 虚高需配合上下文去重 / 唯一性检查。")
    print("- judge 耗尽在 raise_exceptions=False 下降级为 NaN，聚合时按 NaN 过滤，不中断整批评测。")


if __name__ == "__main__":
    main()
