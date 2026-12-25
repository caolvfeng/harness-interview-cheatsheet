"""MiniDeepAgent 循环：模型调用、中间件、工具执行、权限与中断恢复。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .backend import Backend, MemoryBackend, normalize_path
from .middleware import AgentState, Middleware, ModelRequest, apply_state_update
from .permissions import PermissionRule, evaluate_permission
from .tools import ToolRegistry, ToolSpec, make_filesystem_tools
from .types import AIMessage, HumanMessage, Message, ModelResponse, SystemMessage, ToolCall, ToolMessage, ToolResult

Writer = Callable[[str], None]


@dataclass
class InvokeResult:
    status: str
    messages: list[Message]
    state: AgentState
    pending_calls: list[ToolCall] = field(default_factory=list)
    pending_reasons: dict[str, str] = field(default_factory=dict)

    @property
    def final_text(self) -> str:
        for message in reversed(self.messages):
            if message.role == "assistant" and message.content:
                return message.content
        return ""

    @property
    def files(self) -> dict[str, str]:
        backend = self.state.extra.get("backend")
        if isinstance(backend, MemoryBackend):
            return dict(backend.files)
        return {}


class PausedRun:
    def __init__(self, state: AgentState, calls: list[ToolCall], reasons: dict[str, str], turns: int) -> None:
        self.state = state
        self.calls = calls
        self.reasons = reasons
        self.turns = turns


class MiniDeepAgent:
    def __init__(
        self,
        model: Callable[[ModelRequest], ModelResponse],
        tools: list[ToolSpec] | None = None,
        middleware: list[Middleware] | None = None,
        backend: Backend | None = None,
        permissions: list[PermissionRule] | None = None,
        interrupt_on: dict[str, bool] | None = None,
        max_turns: int = 20,
        include_builtin_tools: bool = True,
    ) -> None:
        self.model = model
        self.backend = backend if backend is not None else MemoryBackend()
        self.middleware = list(middleware or [])
        self.permissions = list(permissions or [])
        self.interrupt_on = dict(interrupt_on or {})
        self.max_turns = max_turns
        self.registry = ToolRegistry(tools or [])
        if include_builtin_tools:
            for tool in make_filesystem_tools(self.backend):
                if self.registry.get(tool.name) is None:
                    self.registry.register(tool)
        self._paused: PausedRun | None = None

    # ---------- 公共入口 ----------

    def invoke(
        self,
        messages: list[Message] | str,
        *,
        system_prompt: str = "",
        files: dict[str, str] | None = None,
        extra_state: dict[str, Any] | None = None,
        max_turns: int | None = None,
    ) -> InvokeResult:
        self._paused = None
        if isinstance(messages, str):
            messages = [HumanMessage(content=messages)]
        if files and isinstance(self.backend, MemoryBackend):
            for path, content in files.items():
                self.backend.write(path, content)
        state = AgentState(messages=list(messages), system_prompt=system_prompt)
        state.extra["backend"] = self.backend
        if extra_state:
            state.extra.update(extra_state)
        for mw in self.middleware:
            apply_state_update(state, mw.before_agent(state))
        return self._run(state, 0, max_turns or self.max_turns)

    def resume(self, decisions: dict[str, str]) -> InvokeResult:
        """按 call_id 恢复中断：approve 执行，reject 返回拒绝结果。"""
        if self._paused is None:
            raise RuntimeError("no interrupted run to resume")
        paused = self._paused
        self._paused = None
        state = paused.state
        results: dict[str, ToolResult] = {}
        for call in paused.calls:
            decision = decisions.get(call.id, "reject")
            if call.id in paused.reasons and decision != "approve":
                results[call.id] = ToolResult(
                    content=f"Permission denied by human: {paused.reasons[call.id]}",
                    is_error=True,
                    metadata={"interrupted": True, "decision": decision},
                )
            else:
                if decision == "approve":
                    state.approved_call_ids.add(call.id)
                results[call.id] = self._run_tool(state, call)
        for call in paused.calls:
            result = results[call.id]
            state.messages.append(
                ToolMessage(content=result.content, tool_call_id=call.id, name=call.name, is_error=result.is_error)
            )
        return self._run(state, paused.turns + 1, self.max_turns)

    # ---------- 循环 ----------

    def _run(self, state: AgentState, start_turn: int, max_turns: int) -> InvokeResult:
        turns = start_turn
        while turns < max_turns:
            turns += 1
            state.trace.append({"event": "model_call", "turn": turns})
            request = ModelRequest(
                system_prompt=state.system_prompt,
                messages=[SystemMessage(content=state.system_prompt), *state.messages] if state.system_prompt else list(state.messages),
                tools=self.registry.all(),
            )
            for mw in self.middleware:
                apply_state_update(state, mw.before_model(state))
            for mw in self.middleware:
                request = mw.modify_request(state, request)

            handlers: list[Callable[[ModelRequest], ModelResponse]] = []

            def base_model(req: ModelRequest) -> ModelResponse:
                return self.model(req)

            handler = base_model
            for mw in reversed(self.middleware):
                previous = handler
                handler = lambda req, _mw=mw, _next=previous: _mw.wrap_model_call(state, req, _next)
            response = handler(request)
            if not isinstance(response, ModelResponse):
                raise TypeError("model handler must return ModelResponse")
            for mw in reversed(self.middleware):
                response = mw.after_model(state, response) or response

            assistant = AIMessage(content=response.content, tool_calls=list(response.tool_calls))
            state.messages.append(assistant)
            state.trace.append(
                {"event": "assistant", "turn": turns, "content": response.content, "tool_calls": [c.name for c in response.tool_calls]}
            )

            if not response.tool_calls:
                state.continue_loop = False
                for mw in self.middleware:
                    mw.after_agent(state, assistant)
                if state.continue_loop:
                    continue
                return InvokeResult("completed", state.messages, state)

            reasons = self._interrupt_reasons(state, response.tool_calls)
            if reasons:
                self._paused = PausedRun(state, list(response.tool_calls), reasons, turns - 1)
                state.trace.append({"event": "interrupt", "reasons": reasons})
                return InvokeResult(
                    "interrupted",
                    state.messages,
                    state,
                    pending_calls=list(response.tool_calls),
                    pending_reasons=reasons,
                )

            for call in response.tool_calls:
                result = self._run_tool(state, call)
                state.messages.append(
                    ToolMessage(content=result.content, tool_call_id=call.id, name=call.name, is_error=result.is_error)
                )
                state.trace.append(
                    {"event": "tool_result", "turn": turns, "tool": call.name, "is_error": result.is_error}
                )

        return InvokeResult("max_turns", state.messages, state)

    # ---------- 工具与权限 ----------

    def _tool_operation(self, call: ToolCall) -> tuple[str, str] | None:
        if call.name in {"read_file", "ls", "glob", "grep"}:
            path = call.args.get("file_path") or call.args.get("path") or "/"
            return "read", normalize_path(path)
        if call.name in {"write_file", "edit_file", "delete"}:
            path = call.args.get("file_path") or call.args.get("path") or "/"
            return "write", normalize_path(path)
        return None

    def _interrupt_reasons(self, state: AgentState, calls: list[ToolCall]) -> dict[str, str]:
        reasons: dict[str, str] = {}
        for call in calls:
            if call.id in state.approved_call_ids:
                continue
            if self.interrupt_on.get(call.name):
                reasons[call.id] = f"tool {call.name} requires approval"
                continue
            op = self._tool_operation(call)
            if op is not None:
                decision = evaluate_permission(self.permissions, op[0], op[1])
                if decision == "interrupt":
                    reasons[call.id] = f"permission interrupt on {op[0]} {op[1]}"
        return reasons

    def _run_tool(self, state: AgentState, call: ToolCall) -> ToolResult:
        def base(req_call: ToolCall) -> ToolResult:
            op = self._tool_operation(req_call)
            if op is not None and req_call.id not in state.approved_call_ids:
                decision = evaluate_permission(self.permissions, op[0], op[1])
                if decision == "deny":
                    return ToolResult(
                        content=f"Permission denied: {op[0]} {op[1]} is blocked by rule",
                        is_error=True,
                        metadata={"permission": "deny"},
                    )
            tool = self.registry.get(req_call.name)
            if tool is None:
                return ToolResult(content=f"Error: unknown tool {req_call.name}", is_error=True)
            try:
                raw = tool.func(req_call.args)
            except Exception as exc:  # 工具异常转换为错误结果，循环不崩溃
                return ToolResult(content=f"Error: {type(exc).__name__}: {exc}", is_error=True)
            if isinstance(raw, ToolResult):
                return raw
            return ToolResult(content=str(raw))

        handler = base
        for mw in reversed(self.middleware):
            previous = handler
            handler = lambda c, _mw=mw, _next=previous: _mw.wrap_tool_call(state, c, _next)
        return handler(call)