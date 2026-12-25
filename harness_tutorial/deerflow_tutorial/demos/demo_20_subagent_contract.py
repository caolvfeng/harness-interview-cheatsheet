#!/usr/bin/env python3
"""demo_20 子代理结果契约：状态、必备段落验收与可观测事件序列。

check_contract 校验 completed 状态、非空输出、必备结构段与 turn 预算；产出合格三段式
（结论/证据/待核验）的子代理通过验收；连续 tool_calls 耗尽预算的子代理得到 violations。
同时观察 events 类型序列、usage、turns、tool_calls 与 stats.counts。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.models import ScriptedChatModel
from mini_deerflow.subagents import (
    SubagentBudget,
    SubagentExecutor,
    SubagentSpec,
    check_contract,
)
from mini_deerflow.tools import ToolRegistry, echo_tool


def main() -> None:
    registry = ToolRegistry()
    registry.register(echo_tool())

    executor = SubagentExecutor(SubagentBudget(max_concurrent=1, max_total=4, default_max_turns=3))
    spec = SubagentSpec(
        name="brief-writer",
        description="产出三段式研究简报的子代理",
        system_prompt="按结论、证据、待核验三段输出。",
        allowed_tools=["echo"],
        max_turns=3,
    )

    stage("1. 合格交付：输出含「结论」「证据」「待核验」三段")
    good_model = ScriptedChatModel(
        [
            {
                "content": "结论：采用方案 A，成本最优。\n证据：来源 1 报价表、来源 2 历史 BOM。\n待核验：当前材料口径是否更新。",
                "usage": {"input_tokens": 16, "output_tokens": 24},
            }
        ],
        name="scripted-good",
    )
    good = executor.delegate(spec, "整理简报", model=good_model, registry=registry)
    good_contract = check_contract(
        good,
        required_sections=("结论", "证据", "待核验"),
        min_chars=10,
    ).to_dict()

    stage("2. 不合格交付：连续 tool_calls 耗尽预算，未产出结构化段落")
    bad_model = ScriptedChatModel(
        [
            {
                "content": "",
                "tool_calls": [{"id": f"bad-{idx}", "name": "echo", "args": {"text": "x"}}],
            }
            for idx in range(3)
        ],
        name="scripted-bad",
    )
    bad = executor.delegate(spec, "循环输出", model=bad_model, registry=registry)
    bad_contract = check_contract(
        bad,
        required_sections=("结论", "证据", "待核验"),
        min_chars=10,
    ).to_dict()

    event_types = [event["type"] for event in good.events]

    finish(
        "demo_20_subagent_contract",
        {
            "good_result": good.to_dict(),
            "good_contract": good_contract,
            "bad_result": bad.to_dict(),
            "bad_contract": bad_contract,
            "event_types": event_types,
            "stats": executor.stats(),
        },
    )


if __name__ == "__main__":
    main()
