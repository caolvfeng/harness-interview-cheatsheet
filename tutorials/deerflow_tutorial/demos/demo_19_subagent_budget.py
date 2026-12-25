#!/usr/bin/env python3
"""demo_19 子代理预算：并发上限、总数上限、turn 耗尽、取消与超时。

SubagentBudget 约束 max_concurrent / max_total / default_max_turns / default_timeout_s；
delegate 在准入阶段拒绝超限委派；运行态分别演示 max_turns -> budget_exhausted、
CancelToken(cancel_on_turn) -> cancelled、turn_latency 累积超 timeout_s -> timeout。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.models import ScriptedChatModel
from mini_deerflow.subagents import (
    CancelToken,
    SubagentBudget,
    SubagentExecutor,
    SubagentSpec,
)
from mini_deerflow.tools import ToolRegistry, echo_tool


def _loop_model(turns: int) -> ScriptedChatModel:
    script = [
        {
            "content": "",
            "tool_calls": [{"id": f"loop-{idx}", "name": "echo", "args": {"text": "x"}}],
        }
        for idx in range(turns)
    ]
    return ScriptedChatModel(script, name="scripted-loop")


def _final_model() -> ScriptedChatModel:
    return ScriptedChatModel(
        [{"content": "任务完成。", "usage": {"input_tokens": 8, "output_tokens": 4}}],
        name="scripted-final",
    )


def main() -> None:
    registry = ToolRegistry()
    registry.register(echo_tool())

    budget = SubagentBudget(
        max_concurrent=1,
        max_total=2,
        default_max_turns=3,
        default_timeout_s=10.0,
    )
    executor = SubagentExecutor(budget=budget)
    cases: list[dict] = []

    def record(name: str, result) -> None:
        cases.append(
            {
                "name": name,
                "status": result.status,
                "error_code": (result.error or {}).get("code"),
                "turns": result.turns,
            }
        )

    spec_ok = SubagentSpec(
        name="worker",
        description="正常完成的子代理",
        system_prompt="你是执行子代理。",
        allowed_tools=["echo"],
        max_turns=3,
    )

    stage("a. 手动占用并发槽位，delegate 被拒 max_concurrent_exceeded")
    executor.active.add("sa-busy")
    record(
        "concurrent_rejected",
        executor.delegate(spec_ok, "占用中", model=_final_model(), registry=registry),
    )
    executor.active.discard("sa-busy")

    stage("b. 正常完成一个子代理")
    record(
        "normal_completed",
        executor.delegate(spec_ok, "正常任务", model=_final_model(), registry=registry),
    )

    stage("c. 第二个正常子代理用满 max_total；再委派被拒 max_total_exceeded")
    record(
        "second_completed",
        executor.delegate(spec_ok, "第二个任务", model=_final_model(), registry=registry),
    )
    record(
        "total_rejected",
        executor.delegate(spec_ok, "超额任务", model=_final_model(), registry=registry),
    )

    stage("d. 独立 executor：连续 tool_calls 达到 max_turns -> budget_exhausted")
    ex_turns = SubagentExecutor(
        SubagentBudget(max_concurrent=1, max_total=4, default_max_turns=3, default_timeout_s=10.0)
    )
    loop_spec = SubagentSpec(
        name="looper",
        description="连续调用工具的循环子代理",
        system_prompt="持续调用 echo。",
        allowed_tools=["echo"],
        max_turns=3,
    )
    record(
        "max_turns_exhausted",
        ex_turns.delegate(loop_spec, "循环", model=_loop_model(3), registry=registry),
    )

    stage("e. CancelToken(cancel_on_turn=2) -> cancelled")
    ex_cancel = SubagentExecutor(
        SubagentBudget(max_concurrent=1, max_total=4, default_max_turns=3, default_timeout_s=10.0)
    )
    record(
        "cancelled",
        ex_cancel.delegate(
            loop_spec,
            "等待取消",
            model=_loop_model(3),
            registry=registry,
            cancel_token=CancelToken(cancel_on_turn=2),
        ),
    )

    stage("f. turn_latency_s=1.0 累积超过 timeout_s=1.5 -> timeout")
    ex_timeout = SubagentExecutor(
        SubagentBudget(max_concurrent=1, max_total=4, default_max_turns=3, default_timeout_s=10.0)
    )
    timing_spec = SubagentSpec(
        name="timer",
        description="验证超时边界的子代理",
        system_prompt="持续调用 echo。",
        allowed_tools=["echo"],
        max_turns=3,
        turn_latency_s=1.0,
    )
    record(
        "timeout",
        ex_timeout.delegate(
            timing_spec,
            "等待超时",
            model=_loop_model(3),
            registry=registry,
            timeout_s=1.5,
        ),
    )

    finish(
        "demo_19_subagent_budget",
        {
            "cases": cases,
            "stats": executor.stats(),
        },
    )


if __name__ == "__main__":
    main()
