#!/usr/bin/env python3
"""demo_18 子代理委派：tool_call_id 关联、工具白名单与越权拒绝。

SubagentExecutor.delegate 在受限工具集内运行脚本化模型：先一次 calculator 调用，
再给出最终答案；结果经 correlations 关联父 run 的 tool_call_id；另跑一个白名单
不含 echo 的子代理，模型越权调用 echo，tool_result 事件标记 not ok（tool_not_allowed）。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.models import ScriptedChatModel
from mini_deerflow.subagents import SubagentExecutor, SubagentSpec
from mini_deerflow.tools import ToolRegistry, calculator_tool, echo_tool


def main() -> None:
    registry = ToolRegistry()
    registry.register(echo_tool())
    registry.register(calculator_tool())

    spec = SubagentSpec(
        name="researcher",
        description="检索并做数值计算的研究子代理",
        system_prompt="你是研究子代理：必要时调用 calculator，然后给出有依据的结论。",
        allowed_tools=["echo", "calculator"],
        max_turns=3,
    )
    model = ScriptedChatModel(
        [
            {
                "content": "",
                "tool_calls": [
                    {"id": "call-calc-1", "name": "calculator", "args": {"a": 2, "b": 3, "op": "mul"}}
                ],
            },
            {"content": "结论：2×3=6。", "usage": {"input_tokens": 12, "output_tokens": 6}},
        ],
        name="scripted-researcher",
    )

    stage("1. 委派子代理，绑定父上下文 tool_call_id")
    executor = SubagentExecutor()
    result = executor.delegate(
        spec,
        "计算 2 乘以 3",
        model=model,
        registry=registry,
        tool_call_id="call-sa-1",
    )

    stage("2. 越权用例：白名单仅 calculator，模型先调 echo 被拒")
    restricted_spec = SubagentSpec(
        name="restricted",
        description="只允许 calculator 的受限子代理",
        system_prompt="你只能使用 calculator。",
        allowed_tools=["calculator"],
        max_turns=3,
    )
    restricted_model = ScriptedChatModel(
        [
            {
                "content": "",
                "tool_calls": [{"id": "call-echo-x", "name": "echo", "args": {"text": "x"}}],
            },
            {"content": "已放弃越权工具调用。"},
        ],
        name="scripted-restricted",
    )
    forbidden = executor.delegate(
        restricted_spec,
        "尝试调用 echo",
        model=restricted_model,
        registry=registry,
    )
    rejected_events = [
        event
        for event in forbidden.events
        if event["type"] == "subagent.tool_result" and not event["ok"]
    ]
    forbidden_case = {
        "status": forbidden.status,
        "tool_calls": forbidden.tool_calls,
        "rejected_tool_results": rejected_events,
    }

    stage("4. 父上下文按 execution_id 回查结果并汇总统计")
    parent_lookup = executor.results[result.execution_id].to_dict()
    correlations = dict(executor.correlations)
    stats = executor.stats()

    finish(
        "demo_18_subagent_delegate",
        {
            "result": result.to_dict(),
            "parent_lookup": parent_lookup,
            "correlations": correlations,
            "stats": stats,
            "forbidden_case": forbidden_case,
        },
    )


if __name__ == "__main__":
    main()
