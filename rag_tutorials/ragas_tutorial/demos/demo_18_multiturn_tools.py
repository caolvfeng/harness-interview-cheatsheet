# -*- coding: utf-8 -*-
"""demo_18_multiturn_tools —— 第 18 章：多轮 / Agent 指标（工具调用准确性、工具调用 F1、主题贴合、目标达成）。

展示什么
--------
1. ``ToolCallAccuracy``：``strict_order=True``（默认）与 ``strict_order=False`` 在同序 /
   调换顺序样本上的分数差；
2. ``ToolCallF1``：tp / fp / fn 与分数，对比多调用、少调用样本；
3. ``TopicAdherence``：precision / recall / f1 三档分数（actual 取自最后一条 AIMessage）；
4. ``GoalAccuracy``：judge 缺省走 token 重合阈值 0.5，打印分数与 reason；
5. 四指标一起 ``evaluate()`` 并 ``aggregate()``；非法 ``ToolMessage`` 顺序触发 ValidationError。

对应讲义：第 18 章 §三 工具调用准确性 / §四 工具调用 F1 / §五 主题贴合 / §六 目标达成。
真实锚点：``src/ragas/metrics/_tool_call_accuracy.py``、``_tool_call_f1.py``、
``_topic_adherence.py``、``_goal_accuracy.py``；mini 为规则化近似，非真实 LLM 判定。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import kv, make_multi_turn_dataset, multi_turn_sample, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    AIMessage,
    HumanMessage,
    MultiTurnSample,
    ToolCallAccuracy,
    ToolCallF1,
    ToolMessage,
    TopicAdherence,
    GoalAccuracy,
    ValidationError,
    evaluate,
)

REF_CALLS = [
    {"name": "query_shipment", "args": {"route": "广州-深圳"}},
    {"name": "read_temp", "args": {"id": "TS-1024"}},
]


def _multiturn(actual_calls, topics=None, reference="运单在途，温控正常。",
                reference_calls=None, answer="温控范围二到八摄氏度，当前 4 摄氏度，正常。") -> MultiTurnSample:
    return MultiTurnSample(
        user_input=[
            HumanMessage("查一下广州到深圳的冷链运单状态"),
            AIMessage("", tool_calls=actual_calls),
            ToolMessage("运单 TS-1024 在途", "call_1"),
            HumanMessage("温控是否正常？"),
            AIMessage(answer),
        ],
        reference_tool_calls=reference_calls or (REF_CALLS[:1] if len(actual_calls) == 1 else REF_CALLS),
        reference_topics=topics or ["冷链", "温控"],
        reference=reference,
    )


def main() -> None:
    print("demo_18_multiturn_tools — 多轮 / Agent 指标：工具调用、主题贴合、目标达成")

    print(section("1. ToolCallAccuracy：严格顺序 vs 忽略顺序"))
    shared = multi_turn_sample()
    strict = ToolCallAccuracy(strict_order=True).score(shared)
    loose = ToolCallAccuracy(strict_order=False).score(shared)
    print(kv("shared_strict", {"score": strict.score, "reason": strict.reason,
                                "metadata": strict.metadata}))
    print(kv("shared_non_strict", {"score": loose.score, "reason": loose.reason,
                                    "metadata": loose.metadata}))

    swapped = _multiturn([REF_CALLS[1], REF_CALLS[0]])
    swapped_strict = ToolCallAccuracy(strict_order=True).score(swapped)
    swapped_loose = ToolCallAccuracy(strict_order=False).score(swapped)
    print(kv("swapped_strict", {"score": swapped_strict.score, "reason": swapped_strict.reason}))
    print(kv("swapped_non_strict", {"score": swapped_loose.score, "reason": swapped_loose.reason}))

    print(section("2. ToolCallF1：tp / fp / fn 对比"))
    f1_shared = ToolCallF1().score(shared)
    extra = ToolCallF1().score(_multiturn(REF_CALLS + [{"name": "extra_log", "args": {}}]))
    missing = ToolCallF1().score(_multiturn([REF_CALLS[0]], reference_calls=REF_CALLS))
    print(kv("f1_shared", {"score": f1_shared.score, "reason": f1_shared.reason,
                            "metadata": f1_shared.metadata}))
    print(kv("f1_extra_call", {"score": extra.score, "reason": extra.reason,
                                "metadata": extra.metadata}))
    print(kv("f1_missing_call", {"score": missing.score, "reason": missing.reason,
                                  "metadata": missing.metadata}))

    print(section("3. TopicAdherence：precision / recall / f1"))
    for mode in ("precision", "recall", "f1"):
        result = TopicAdherence(mode=mode).score(shared)
        print(kv(f"topic_{mode}", {"score": result.score, "reason": result.reason,
                                    "metadata": result.metadata}))
    single_char = _multiturn([REF_CALLS[0]], topics=["温", "控"], answer="温控正常。")
    for mode in ("precision", "recall", "f1"):
        result = TopicAdherence(mode=mode).score(single_char)
        print(kv(f"topic_local_{mode}", {"score": result.score, "metadata": result.metadata}))

    print(section("4. GoalAccuracy：token 重合近似（缺省阈值 0.5）"))
    goal = GoalAccuracy().score(shared)
    print(kv("goal_accuracy", {"score": goal.score, "reason": goal.reason,
                                "metadata": goal.metadata}))

    print(section("5. 四指标批量 evaluate"))
    dataset = make_multi_turn_dataset()
    result = evaluate(
        dataset,
        metrics=["tool_call_accuracy", ToolCallF1(), "topic_adherence", "goal_accuracy"],
    )
    print(kv("aggregate", {k: round(v, 6) for k, v in sorted(result.aggregate().items())}))

    print(section("6. 非法 ToolMessage 顺序校验"))
    try:
        MultiTurnSample(
            user_input=[HumanMessage("查一下运单"), ToolMessage("运单在途", "call_1")],
            reference_tool_calls=[{"name": "query_shipment"}],
        )
    except ValidationError as exc:
        print(kv("invalid_order_error", f"{type(exc).__name__}: {exc}"))

    print(section("结论"))
    print("- ToolCallAccuracy 默认严格顺序；strict_order=False 先按 name 排序再对齐，调换顺序也能对齐。")
    print("- ToolCallF1 是无序集合匹配：tp=交集、fp=多出、fn=漏掉，顺序不影响 F1。")
    print("- TopicAdherence 的 actual 来自最后一条 AIMessage；GoalAccuracy 缺省按回答与目标的 token 重合 ≥ 0.5 判达成。")


if __name__ == "__main__":
    main()
