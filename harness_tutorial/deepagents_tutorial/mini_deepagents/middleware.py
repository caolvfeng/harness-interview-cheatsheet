"""中间件基类与请求/状态结构，对应真实 DeepAgents 的 AgentMiddleware 钩子。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .types import Message, ModelResponse, ToolCall, ToolResult
from .tools import ToolSpec


@dataclass
class ModelRequest:
    system_prompt: str
    messages: list[Message]
    tools: list[ToolSpec]


@dataclass
class AgentState:
    messages: list[Message] = field(default_factory=list)
    system_prompt: str = ""
    todos: list[dict[str, Any]] = field(default_factory=list)
    memory_contents: dict[str, str] = field(default_factory=dict)
    skills: list[dict[str, Any]] = field(default_factory=list)
    pinned_skills: list[str] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    continue_loop: bool = False
    extra: dict[str, Any] = field(default_factory=dict)
    approved_call_ids: set[str] = field(default_factory=set)


class Middleware:
    """教学版中间件基类：钩子签名保持与真实实现同构。"""

    name = "Middleware"

    def before_agent(self, state: AgentState) -> dict[str, Any] | None:
        return None

    def before_model(self, state: AgentState) -> dict[str, Any] | None:
        return None

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        return request

    def wrap_model_call(
        self,
        state: AgentState,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        return handler(request)

    def after_model(self, state: AgentState, response: ModelResponse) -> ModelResponse:
        return response

    def wrap_tool_call(
        self,
        state: AgentState,
        call: ToolCall,
        handler: Callable[[ToolCall], ToolResult],
    ) -> ToolResult:
        return handler(call)

    def after_agent(self, state: AgentState, final_message: Message) -> None:
        return None


def apply_state_update(state: AgentState, update: dict[str, Any] | None) -> None:
    if not update:
        return
    for key, value in update.items():
        if not hasattr(state, key):
            raise AttributeError(f"unknown state field: {key}")
        setattr(state, key, value)


class ToolExclusionMiddleware(Middleware):
    """按工具名隐藏工具，类似真实 `_ToolExclusionMiddleware`。"""

    name = "ToolExclusionMiddleware"

    def __init__(self, excluded: list[str]) -> None:
        self.excluded = set(excluded)

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        request.tools = [tool for tool in request.tools if tool.name not in self.excluded]
        return request


class ObserverMiddleware(Middleware):
    """记录钩子顺序，供 demo_01 与测试观察中间件管线。"""

    name = "ObserverMiddleware"

    def __init__(self, label: str = "observer", events: list[str] | None = None) -> None:
        self.label = label
        self.events = events if events is not None else []

    def _log(self, hook: str) -> None:
        self.events.append(f"{self.label}:{hook}")

    def before_agent(self, state: AgentState) -> dict[str, Any] | None:
        self._log("before_agent")
        return None

    def before_model(self, state: AgentState) -> dict[str, Any] | None:
        self._log("before_model")
        return None

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        self._log("modify_request")
        return request

    def wrap_model_call(self, state, request, handler):
        self._log("wrap_model_call:before")
        response = handler(request)
        self._log("wrap_model_call:after")
        return response

    def after_model(self, state: AgentState, response: ModelResponse) -> ModelResponse:
        self._log("after_model")
        return response

    def wrap_tool_call(self, state, call, handler):
        self._log(f"wrap_tool_call:{call.name}:before")
        result = handler(call)
        self._log(f"wrap_tool_call:{call.name}:after")
        return result

    def after_agent(self, state: AgentState, final_message: Message) -> None:
        self._log("after_agent")