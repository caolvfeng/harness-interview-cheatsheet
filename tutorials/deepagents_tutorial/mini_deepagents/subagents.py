"""子智能体与 task 工具：isolated 与 fork 两种上下文模式。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .loop import MiniDeepAgent
from .middleware import AgentState, Middleware, ModelRequest
from .types import HumanMessage, ToolCall, ToolResult
from .tools import ToolSpec


@dataclass
class SubAgentSpec:
    name: str
    description: str
    system_prompt: str = ""
    tools: list[Any] | None = None
    mode: str = "isolated"  # isolated | fork
    model: Callable | None = None
    middleware: list[Middleware] = field(default_factory=list)


class SubAgentMiddleware(Middleware):
    """把子智能体暴露为 `task` 工具，并在父循环里执行。"""

    name = "SubAgentMiddleware"

    def __init__(self, parent: MiniDeepAgent, specs: list[SubAgentSpec] | None = None) -> None:
        self.parent = parent
        registered = list(specs or [])
        if not any(spec.name == "general-purpose" for spec in registered):
            registered.insert(
                0,
                SubAgentSpec(
                    name="general-purpose",
                    description="通用子智能体，适合委派需要独立上下文的多步子任务",
                ),
            )
        names = {spec.name for spec in registered}
        if len(names) != len(registered):
            raise ValueError("duplicate subagent names")
        self.specs = {spec.name: spec for spec in registered}
        self.runs: list[dict[str, Any]] = []

    def describe_agents(self) -> str:
        return "\n".join(f"- {spec.name}: {spec.description}" for spec in self.specs.values())

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        if all(tool.name != "task" for tool in request.tools):
            request.tools.append(
                ToolSpec(
                    "task",
                    f"把任务委派给子智能体，可用子智能体：\n{self.describe_agents()}",
                    {
                        "type": "object",
                        "properties": {
                            "description": {"type": "string"},
                            "subagent_type": {"type": "string", "enum": list(self.specs)},
                        },
                        "required": ["description", "subagent_type"],
                    },
                    lambda args: "",
                )
            )
        return request

    def wrap_tool_call(self, state: AgentState, call: ToolCall, handler: Callable[[ToolCall], ToolResult]) -> ToolResult:
        if call.name != "task":
            return handler(call)
        name = str(call.args.get("subagent_type", "general-purpose"))
        spec = self.specs.get(name)
        if spec is None:
            return ToolResult(f"Error: unknown subagent_type {name!r}", is_error=True)
        description = str(call.args.get("description", "")).strip()
        if not description:
            return ToolResult("Error: description is required", is_error=True)
        child = MiniDeepAgent(
            model=spec.model or self.parent.model,
            tools=spec.tools or [],
            middleware=spec.middleware,
            backend=self.parent.backend,
            max_turns=self.parent.max_turns,
            include_builtin_tools=True,
        )
        if spec.mode == "fork":
            # fork 继承父对话与系统提示；isolated 只看到委派任务
            child_messages = [*state.messages[:-1], HumanMessage(content=description)]
            child_system = state.system_prompt
        else:
            child_messages = [HumanMessage(content=description)]
            child_system = spec.system_prompt
        result = child.invoke(child_messages, system_prompt=child_system)
        record = {
            "name": spec.name,
            "mode": spec.mode,
            "parent_message_count": len(state.messages),
            "child_message_count": len(result.messages),
            "child_saw": [m.content[:80] for m in result.messages if m.role == "user"],
            "result": result.final_text,
            "status": result.status,
        }
        self.runs.append(record)
        state.extra.setdefault("subagent_runs", []).append(record)
        state.trace.append({"event": "subagent_done", "name": spec.name, "mode": spec.mode})
        return ToolResult(content=result.final_text, metadata={"subagent": spec.name, "mode": spec.mode})