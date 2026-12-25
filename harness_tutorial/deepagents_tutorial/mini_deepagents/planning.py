"""任务规划中间件：提供 write_todos 工具与可选计划闸门。"""

from __future__ import annotations

from typing import Any, Callable

from .middleware import AgentState, Middleware, ModelRequest
from .types import ToolCall, ToolResult
from .tools import ToolSpec

TODO_SCHEMA = {
    "type": "object",
    "properties": {
        "todos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "content": {"type": "string"},
                    "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]},
                },
                "required": ["content", "status"],
            },
        }
    },
    "required": ["todos"],
}

MUTATING_TOOLS = {"write_file", "edit_file", "delete"}


class PlanningMiddleware(Middleware):
    """对应真实 DeepAgents 0.7.37 的规划边界。

    0.7.37 默认不挂 TodoListMiddleware；只有 codex profile 等会显式加入。
    本中间件注册 `write_todos`，并可选拦截无 in_progress 任务时的副作用工具。
    """

    name = "PlanningMiddleware"

    def __init__(self, enforce_gate: bool = True) -> None:
        self.enforce_gate = enforce_gate
        self.blocked_calls: list[str] = []

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        if all(tool.name != "write_todos" for tool in request.tools):
            request.tools.insert(
                0,
                ToolSpec(
                    "write_todos",
                    "写入或更新任务清单；至少一项为 in_progress 才能执行写入类工具",
                    TODO_SCHEMA,
                    lambda args: "",
                ),
            )
        return request

    def wrap_tool_call(self, state: AgentState, call: ToolCall, handler: Callable[[ToolCall], ToolResult]) -> ToolResult:
        if call.name == "write_todos":
            todos = call.args.get("todos")
            if not isinstance(todos, list) or not todos:
                return ToolResult("Error: todos must be a non-empty list", is_error=True)
            cleaned: list[dict[str, Any]] = []
            for item in todos:
                status = item.get("status")
                if status not in {"pending", "in_progress", "completed"}:
                    return ToolResult(f"Error: invalid status {status!r}", is_error=True)
                cleaned.append({"content": str(item.get("content", "")), "status": status})
            state.todos = cleaned
            state.trace.append({"event": "todos_updated", "count": len(cleaned)})
            return ToolResult(f"updated {len(cleaned)} todos")
        if self.enforce_gate and call.name in MUTATING_TOOLS:
            active = [todo for todo in state.todos if todo.get("status") == "in_progress"]
            if not active:
                self.blocked_calls.append(call.name)
                return ToolResult(
                    "Error: plan gate blocked this write; call write_todos first and keep exactly one in_progress item",
                    is_error=True,
                    metadata={"blocked_by_plan_gate": True},
                )
        return handler(call)