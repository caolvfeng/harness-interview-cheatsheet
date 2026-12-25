"""2. ThreadState：线程状态字段契约、消息角色与 reducer。

LeadAgent 跑一个带 echo 工具调用的两轮 run，观察 checkpoint state 中的字段、
消息角色序列、标题派生与 usage 累计；再独立演示 add_messages 的 replace / append。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import (
    AIMessage,
    HumanMessage,
    LeadAgent,
    ScriptedChatModel,
    ToolRegistry,
    add_messages,
    echo_tool,
)


def main() -> None:
    stage("LeadAgent 跑一个带 echo 工具调用的 run")
    registry = ToolRegistry()
    registry.register(echo_tool())
    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {"id": "call-1", "name": "echo", "args": {"text": "hello deerflow"}}
                ],
            },
            {"content": "已完成 echo 调用，回复结束。"},
        ],
        name="scripted-lead",
    )
    agent = LeadAgent(model=model, registry=registry)
    result = agent.run("t-thread-state", "请调用 echo 工具回显一句话", run_id="run-ts-1")
    state = result.state

    stage("检查 checkpoint state 字段与消息角色")
    state_keys = sorted(state.keys())
    message_roles = [m.role for m in state["messages"]]

    stage("add_messages 独立演示：同 id 覆盖、新 id 追加")
    left = [
        AIMessage(id="a1", content="旧回答"),
        HumanMessage(id="h1", content="旧问题"),
    ]
    right = [
        AIMessage(id="a1", content="新回答"),
        HumanMessage(id="h2", content="新问题"),
    ]
    merged = add_messages(left, right)

    finish(
        "demo_02_thread_state",
        {
            "state_keys": state_keys,
            "message_roles": message_roles,
            "title": state.get("title"),
            "usage": state.get("usage"),
            "reducer_result": {
                "ids": [m.id for m in merged],
                "roles": [m.role for m in merged],
                "contents": [m.content for m in merged],
            },
            "status": result.status,
        },
    )


if __name__ == "__main__":
    main()
