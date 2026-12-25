"""demo 14：自定义 AgentMiddleware：扩展 state_schema、wrap_model_call 注入预算、wrap_tool_call 拦截调用。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import SystemMessage, ToolMessage

from demos._support import ScriptedChatModel, final, system_text_from_request, tool_call


class AuditState(AgentState):
    audit: list[str]


class AuditMiddleware(AgentMiddleware):
    name = "AuditMiddleware"
    state_schema = AuditState

    def __init__(self) -> None:
        self.seen_system_prompt = ""
        self.blocked: list[str] = []

    def before_agent(self, state: AuditState, runtime: Any) -> dict[str, Any] | None:
        return {"audit": ["before_agent"]}

    def wrap_model_call(self, request: Any, handler: Any) -> Any:
        prompt = f"{request.system_prompt}\n\n[预算提醒] 单次任务最多调用 6 次模型。"
        self.seen_system_prompt = prompt
        request = request.override(system_message=SystemMessage(content=prompt))
        return handler(request)

    def wrap_tool_call(self, request: Any, handler: Any) -> Any:
        call = request.tool_call
        path = str(call.get("args", {}).get("file_path", ""))
        if call["name"] == "write_file" and path.startswith("/blocked/"):
            self.blocked.append(path)
            return ToolMessage(
                content="Error: blocked by AuditMiddleware",
                tool_call_id=call["id"],
                name=call["name"],
                status="error",
            )
        return handler(request)


def main() -> None:
    middleware = AuditMiddleware()
    model = ScriptedChatModel(
        script=[
            tool_call("write_file", {"file_path": "/blocked/a.txt", "content": "x"}, "call_blocked"),
            tool_call("write_file", {"file_path": "/ok.txt", "content": "allowed"}, "call_ok"),
            final("审计中间件已拦截越权写入。"),
        ]
    )
    agent = create_deep_agent(model=model, tools=[], backend=StateBackend(), middleware=[middleware])
    result = agent.invoke({"messages": [{"role": "user", "content": "写两个文件"}]})
    print("自定义状态 audit：", result.get("audit"))
    print("模型系统提示包含预算提醒：", "[预算提醒]" in system_text_from_request(model.requests[0]))
    print("被拦截路径：", middleware.blocked)
    print("最终文件：", sorted(result.get("files", {})))
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()