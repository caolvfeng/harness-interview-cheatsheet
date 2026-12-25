"""demo 01：观察真实 create_deep_agent 的中间件钩子顺序与默认工具。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware

from demos._support import ScriptedChatModel, final, tool_call


class TraceMiddleware(AgentMiddleware):
    name = "TraceMiddleware"

    def __init__(self) -> None:
        self.events: list[str] = []

    def before_agent(self, state: dict[str, Any], runtime: Any) -> dict[str, Any] | None:
        self.events.append("before_agent")
        return None

    def before_model(self, state: dict[str, Any], runtime: Any) -> dict[str, Any] | None:
        self.events.append("before_model")
        return None

    def wrap_model_call(self, request: Any, handler: Any) -> Any:
        self.events.append("wrap_model_call:before")
        response = handler(request)
        self.events.append("wrap_model_call:after")
        return response

    def after_model(self, state: dict[str, Any], runtime: Any) -> dict[str, Any] | None:
        self.events.append("after_model")
        return None

    def wrap_tool_call(self, request: Any, handler: Any) -> Any:
        name = request.tool_call["name"]
        self.events.append(f"wrap_tool_call:{name}:before")
        result = handler(request)
        self.events.append(f"wrap_tool_call:{name}:after")
        return result

    def after_agent(self, state: dict[str, Any], runtime: Any) -> dict[str, Any] | None:
        self.events.append("after_agent")
        return None


def main() -> None:
    trace = TraceMiddleware()
    model = ScriptedChatModel(
        script=[
            tool_call("write_file", {"file_path": "/trace.txt", "content": "hello"}, "call_write"),
            final("已写入 /trace.txt"),
        ]
    )
    agent = create_deep_agent(model=model, tools=[], middleware=[trace], system_prompt="你是一个用于观察钩子顺序的 Agent。")
    result = agent.invoke({"messages": [{"role": "user", "content": "请写一个文件"}]})
    print("默认绑定工具：", ", ".join(model.bound_tool_names))
    print("是否包含 write_todos：", "write_todos" in model.bound_tool_names)
    print("钩子顺序：")
    for event in trace.events:
        print(" -", event)
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()