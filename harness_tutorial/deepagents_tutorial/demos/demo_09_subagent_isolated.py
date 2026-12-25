"""demo 09：task 工具委派子智能体，isolated 模式只让子智能体看到委派任务。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend

from demos._support import ScriptedChatModel, final, last_tool_messages, tool_call


def main() -> None:
    model = ScriptedChatModel(
        script=[
            tool_call(
                "task",
                {"description": "读取 /brief.md，用一句话总结结论。", "subagent_type": "general-purpose"},
                "call_task",
            ),
            final("子智能体结论：DeepAgents 用中间件栈组装 Harness。"),
            final("已委派子智能体完成总结。"),
        ]
    )
    agent = create_deep_agent(model=model, tools=[], backend=StateBackend())
    result = agent.invoke(
        {
            "messages": [
                {"role": "user", "content": "背景：请保持结论简短。"},
                {"role": "assistant", "content": "了解。"},
                {"role": "user", "content": "总结 /brief.md 的核心结论。"},
            ],
            "files": {"/brief.md": {"content": "DeepAgents 用中间件栈组装 Harness。\n", "created_at": "2026-01-01T00:00:00Z", "modified_at": "2026-01-01T00:00:00Z"}},
        }
    )
    child_request = model.requests[1]
    child_messages = child_request["messages"]
    print("主智能体请求消息数：", len(model.requests[0]["messages"]))
    print("子智能体请求消息数：", len(child_messages))
    print("子智能体消息角色：", [m["type"] for m in child_messages])
    print("子智能体是否看到父对话背景：", any("背景：请保持结论简短" in m["content"] for m in child_messages))
    task_message = last_tool_messages(result)[0]
    print("task 工具返回：", task_message.content)
    print("主智能体最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()