"""10. 目标与规划：todos、goal 状态与完成判定。

跑一个带 manage_todos 工具的 agent；随后用 checkpointer 更新 state 的 todos 与 goal
（含 condition / evidence），再读回 get_state。goal 完成判定：condition 关键词
全部被 evidence 文本覆盖即视为完成。
"""
from __future__ import annotations

import copy

from _common import finish, stage

from mini_deerflow import (
    LeadAgent,
    ScriptedChatModel,
    Tool,
    ToolRegistry,
)


def goal_completed(goal: dict) -> bool:
    condition = goal.get("condition", "")
    keywords = [k for k in condition.replace("，", " ").replace("、", " ").split() if k]
    evidence_text = " ".join(goal.get("evidence", []))
    return all(keyword in evidence_text for keyword in keywords)


def main() -> None:
    registry = ToolRegistry()

    def manage_todos(args: dict, ctx) -> str:
        items = args.get("items", [])
        return "todos 更新为：" + "；".join(items)

    registry.register(
        Tool(
            name="manage_todos",
            description="更新任务清单",
            parameters={
                "type": "object",
                "properties": {"items": {"type": "array", "items": {"type": "string"}}},
                "required": ["items"],
            },
            handler=manage_todos,
            source="builtin",
        )
    )

    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "call-1",
                        "name": "manage_todos",
                        "args": {"items": ["整理需求", "收集证据", "完成核算"]},
                    }
                ],
            },
            {"content": "任务清单已更新。"},
        ],
        name="scripted-goal",
    )

    agent = LeadAgent(model=model, registry=registry)
    thread = "t-goal"
    agent.run(thread, "梳理本次成本核算目标", run_id="run-goal-1")

    stage("用 checkpointer 更新 todos 与 goal")
    cp = agent.checkpointer.get(thread)
    state = copy.deepcopy(cp.state)
    state["todos"] = ["整理需求", "收集证据", "完成核算"]
    state["goal"] = {
        "status": "active",
        "condition": "收集证据 完成核算",
        "evidence": ["已收集证据材料", "完成核算比对"],
    }
    agent.checkpointer.put(
        thread,
        state,
        next=cp.next,
        step=cp.step,
        parent_id=cp.checkpoint_id,
        status="done",
        metadata={"updated": True},
    )
    read_back = agent.checkpointer.get(thread)

    finish(
        "demo_10_goal_todos",
        {
            "todos": read_back.state.get("todos"),
            "goal": read_back.state.get("goal"),
            "goal_completed": goal_completed(read_back.state.get("goal", {})),
            "checkpoint_next": read_back.next,
        },
    )


if __name__ == "__main__":
    main()
