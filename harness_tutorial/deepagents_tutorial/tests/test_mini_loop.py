from __future__ import annotations

import pytest

from mini_deepagents.backend import MemoryBackend
from mini_deepagents.loop import MiniDeepAgent
from mini_deepagents.middleware import AgentState, Middleware, ModelRequest, ObserverMiddleware, ToolExclusionMiddleware, apply_state_update
from mini_deepagents.permissions import PermissionRule
from mini_deepagents.tools import ToolSpec
from mini_deepagents.types import ModelResponse, ToolResult

from conftest import ScriptedModel, tc


def make_agent(responses, backend=None, **kwargs):
    model = ScriptedModel(responses)
    agent = MiniDeepAgent(model=model, backend=backend or MemoryBackend(), **kwargs)
    return agent, model


def test_apply_state_update_sets_fields():
    state = AgentState()
    apply_state_update(state, {"system_prompt": "hi"})
    assert state.system_prompt == "hi"
    apply_state_update(state, None)
    with pytest.raises(AttributeError):
        apply_state_update(state, {"nope": 1})


def test_observer_hook_order_and_tool_exclusion():
    events = []
    observer = ObserverMiddleware("obs", events)

    def echo(args):
        return "echoed"

    backend = MemoryBackend()
    agent = MiniDeepAgent(
        model=ScriptedModel([ModelResponse(tool_calls=[tc("1", "echo", {"x": "1"})]), ModelResponse(content="done")]),
        tools=[ToolSpec("echo", "e", {}, echo)],
        middleware=[observer, ToolExclusionMiddleware(["read_file", "delete"])],
        backend=backend,
    )
    result = agent.invoke("go")
    assert result.status == "completed"
    assert events[0] == "obs:before_agent"
    assert "obs:wrap_model_call:before" in events and "obs:wrap_model_call:after" in events
    assert events.index("obs:wrap_tool_call:echo:before") < events.index("obs:wrap_tool_call:echo:after")
    assert events[-1] == "obs:after_agent"
    request = agent.model.requests[0]
    assert all(t.name not in {"read_file", "delete"} for t in request.tools)
    assert "echo" in [t.name for t in request.tools]


def test_simple_final_answer_no_tools():
    agent, model = make_agent(["hello"])
    result = agent.invoke("hi")
    assert result.status == "completed"
    assert result.final_text == "hello"
    assert len(model.requests) == 1
    assert [m.role for m in result.messages] == ["user", "assistant"]


def test_string_prompt_becomes_human_and_system_prompt_injected():
    agent, model = make_agent(["ok"])
    result = agent.invoke("go", system_prompt="你是助手")
    assert result.messages[0].content == "go"
    request = model.requests[0]
    assert request.system_prompt == "你是助手"
    assert request.messages[0].role == "system"
    assert request.messages[0].content == "你是助手"


def test_multiple_tool_calls_in_one_turn():
    def add(args):
        return str(args["a"] + args["b"])

    agent, _ = make_agent(
        [ModelResponse(tool_calls=[tc("1", "add", {"a": 1, "b": 2}), tc("2", "add", {"a": 3, "b": 4})]), ModelResponse(content="7")],
        tools=[ToolSpec("add", "add", {}, add)],
    )
    result = agent.invoke("sum")
    tool_messages = [m for m in result.messages if m.role == "tool"]
    assert [m.content for m in tool_messages] == ["3", "7"]
    assert [m.tool_call_id for m in tool_messages] == ["1", "2"]
    assert result.final_text == "7"


def test_max_turns_returns_status():
    agent, _ = make_agent(
        [ModelResponse(tool_calls=[tc("1", "ls", {})])] * 5,
        max_turns=2,
    )
    result = agent.invoke("loop forever")
    assert result.status == "max_turns"
    assert len(agent.model.requests) == 2


def test_unknown_tool_returns_error_without_crash():
    agent, _ = make_agent([ModelResponse(tool_calls=[tc("1", "nope", {})]), ModelResponse(content="recovered")])
    result = agent.invoke("x")
    tool_message = [m for m in result.messages if m.role == "tool"][0]
    assert tool_message.is_error is True
    assert "unknown tool" in tool_message.content
    assert result.final_text == "recovered"


def test_tool_exception_becomes_error_result():
    def boom(args):
        raise RuntimeError("kaboom")

    agent, _ = make_agent(
        [ModelResponse(tool_calls=[tc("1", "boom", {})]), ModelResponse(content="handled")],
        tools=[ToolSpec("boom", "b", {}, boom)],
    )
    result = agent.invoke("x")
    tool_message = [m for m in result.messages if m.role == "tool"][0]
    assert tool_message.is_error is True
    assert "RuntimeError: kaboom" in tool_message.content
    assert result.final_text == "handled"


def test_tool_result_object_is_preserved():
    agent, _ = make_agent(
        [ModelResponse(tool_calls=[tc("1", "t", {})]), ModelResponse(content="ok")],
        tools=[ToolSpec("t", "t", {}, lambda args: ToolResult("obj", metadata={"k": 1}))],
    )
    call_result = agent._run_tool(agent.invoke("x").state, tc("9", "t", {}))
    assert call_result.content == "obj"
    assert call_result.metadata == {"k": 1}


def test_permission_deny_write():
    backend = MemoryBackend()
    agent, _ = make_agent(
        [ModelResponse(tool_calls=[tc("1", "write_file", {"file_path": "/secrets/a.txt", "content": "x"})]), ModelResponse(content="blocked")],
        backend=backend,
        permissions=[PermissionRule(["write"], ["/secrets/**"], "deny")],
    )
    result = agent.invoke("write secret")
    tool_message = [m for m in result.messages if m.role == "tool"][0]
    assert tool_message.is_error is True
    assert "Permission denied" in tool_message.content
    assert backend.list_files() == []


def test_permission_interrupt_approve_and_reject():
    backend = MemoryBackend()
    rules = [PermissionRule(["write"], ["/prod/**"], "interrupt")]
    agent, _ = make_agent(
        [
            ModelResponse(tool_calls=[tc("c1", "write_file", {"file_path": "/prod/a.txt", "content": "x"})]),
            ModelResponse(content="approved done"),
        ],
        backend=backend,
        permissions=rules,
    )
    paused = agent.invoke("write")
    assert paused.status == "interrupted"
    assert paused.pending_calls[0].id == "c1"
    resumed = agent.resume({"c1": "approve"})
    assert resumed.status == "completed"
    assert backend.read("/prod/a.txt") == "x"
    assert resumed.final_text == "approved done"


def test_permission_interrupt_reject():
    backend = MemoryBackend()
    agent, _ = make_agent(
        [
            ModelResponse(tool_calls=[tc("c1", "write_file", {"file_path": "/prod/a.txt", "content": "x"})]),
            ModelResponse(content="rejected done"),
        ],
        backend=backend,
        permissions=[PermissionRule(["write"], ["/prod/**"], "interrupt")],
    )
    agent.invoke("write")
    resumed = agent.resume({"c1": "reject"})
    assert resumed.status == "completed"
    assert backend.list_files() == []
    tool_message = [m for m in resumed.messages if m.role == "tool"][0]
    assert tool_message.is_error is True
    assert "denied by human" in tool_message.content


def test_interrupt_on_tool_name_and_resume_without_pause():
    backend = MemoryBackend()
    agent, _ = make_agent(
        [
            ModelResponse(tool_calls=[tc("c1", "write_file", {"file_path": "/a.txt", "content": "x"})]),
            ModelResponse(content="done"),
        ],
        backend=backend,
        interrupt_on={"write_file": True},
    )
    with pytest.raises(RuntimeError):
        agent.resume({})
    paused = agent.invoke("x")
    assert paused.status == "interrupted"
    assert paused.pending_reasons["c1"].startswith("tool write_file")
    resumed = agent.resume({"c1": "approve"})
    assert backend.read("/a.txt") == "x"
    assert resumed.status == "completed"


def test_custom_middleware_wrap_model_and_tool():
    class Gate(Middleware):
        def wrap_model_call(self, state, request, handler):
            request.system_prompt += "\n[budget]"
            return handler(request)

        def wrap_tool_call(self, state, call, handler):
            if call.name == "write_file":
                return ToolResult("blocked by gate", is_error=True)
            return handler(call)

    backend = MemoryBackend()
    agent, model = make_agent(
        [ModelResponse(tool_calls=[tc("1", "write_file", {"file_path": "/a.txt", "content": "x"})]), ModelResponse(content="done")],
        backend=backend,
        middleware=[Gate()],
    )
    result = agent.invoke("x", system_prompt="sys")
    assert model.requests[0].system_prompt.endswith("[budget]")
    assert backend.list_files() == []
    tool_message = [m for m in result.messages if m.role == "tool"][0]
    assert tool_message.content == "blocked by gate"


def test_files_passed_to_invoke_written_to_backend():
    agent, _ = make_agent(["ok"])
    result = agent.invoke("read", files={"/a.txt": "A"})
    assert result.files == {"/a.txt": "A"}