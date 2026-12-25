"""demo 10：实验性 mode='fork' 子智能体继承父对话，与 isolated 对比。"""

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
                {"description": "基于刚才的对话背景，补充一句结论。", "subagent_type": "reviewer"},
                "call_fork_task",
            ),
            final("fork 子智能体：背景已继承，结论是中间件栈可替换。"),
            final("主智能体：已收到 fork 子智能体补充。"),
        ]
    )
    agent = create_deep_agent(
        model=model,
        tools=[],
        backend=StateBackend(),
        subagents=[
            {
                "name": "reviewer",
                "description": "继承父对话上下文的 fork 子智能体",
                "mode": "fork",
                "system_prompt": "你是复核者，请结合已有对话补充结论。",
            }
        ],
    )
    result = agent.invoke(
        {
            "messages": [
                {"role": "user", "content": "背景：DeepAgents 的中间件栈由 create_deep_agent 装配。"},
                {"role": "assistant", "content": "明白，中间件可以替换。"},
                {"role": "user", "content": "请让 reviewer 复核。"},
            ]
        }
    )
    child_request = model.requests[1]
    child_messages = child_request["messages"]
    print("fork 子智能体消息数：", len(child_messages))
    print("fork 子智能体是否看到父对话背景：", any("create_deep_agent 装配" in m["content"] for m in child_messages))
    print("fork 子智能体消息角色：", [m["type"] for m in child_messages])
    print("task 工具返回：", last_tool_messages(result)[0].content)
    print("主智能体最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()