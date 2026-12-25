from __future__ import annotations

import pytest

from mini_deepagents.backend import MemoryBackend
from mini_deepagents.loop import MiniDeepAgent
from mini_deepagents.memory import MemoryMiddleware, strip_html_comments
from mini_deepagents.middleware import AgentState
from mini_deepagents.planning import PlanningMiddleware
from mini_deepagents.rubric import GraderVerdict, RubricMiddleware
from mini_deepagents.skills import SkillsMiddleware, load_skills, parse_skill_md
from mini_deepagents.subagents import SubAgentMiddleware, SubAgentSpec
from mini_deepagents.summarization import (
    SummarizationMiddleware,
    ToolOutputSlimMiddleware,
    default_summarizer,
    estimate_messages_tokens,
    estimate_tokens,
)
from mini_deepagents.tools import ToolSpec
from mini_deepagents.types import AIMessage, HumanMessage, ModelResponse, ToolMessage

from conftest import ScriptedModel, tc


def test_estimate_tokens_and_messages():
    assert estimate_tokens("") == 1
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcdefgh") == 2
    messages = [HumanMessage(content="a" * 40), AIMessage(content="b" * 40, tool_calls=[tc("1", "ls", {"path": "/"})])]
    assert estimate_messages_tokens(messages) > 20


def test_default_summarizer_contains_sections():
    text = default_summarizer(
        [
            HumanMessage(content="完成报告"),
            ToolMessage(content="资料一", name="read_file"),
            ToolMessage(content="资料二", name="read_file"),
            ToolMessage(content="资料三", name="read_file"),
            ToolMessage(content="资料四", name="read_file"),
        ]
    )
    assert "## 目标" in text and "完成报告" in text
    assert "## 已完成" in text
    assert "资料一" in text and "资料三" in text
    assert "## 下一步" in text


def test_summarization_triggers_and_offloads():
    backend = MemoryBackend()
    middleware = SummarizationMiddleware(trigger_tokens=10, keep_messages=2, session_id="s1", backend=backend)
    messages = [HumanMessage(content="x" * 40), AIMessage(content="y" * 40), HumanMessage(content="recent"), AIMessage(content="last")]
    state = AgentState(messages=messages)
    middleware.before_model(state)
    assert len(state.messages) == 3
    assert state.messages[0].content.startswith("[上下文摘要]")
    assert "完整历史已写入 /conversation_history/s1.md" in state.messages[0].content
    history = backend.read("/conversation_history/s1.md")
    assert "## user" in history and "## assistant" in history
    assert len(middleware.events) == 1
    assert middleware.events[0]["summarized"] == 2
    assert state.trace[-1]["event"] == "summarize"


def test_summarization_skips_below_threshold_and_short_history():
    backend = MemoryBackend()
    middleware = SummarizationMiddleware(trigger_tokens=1000, keep_messages=2, backend=backend)
    state = AgentState(messages=[HumanMessage(content="hi")])
    middleware.before_model(state)
    assert len(state.messages) == 1
    assert middleware.events == []
    short = SummarizationMiddleware(trigger_tokens=1, keep_messages=5, backend=backend)
    state2 = AgentState(messages=[HumanMessage(content="x" * 100)] * 3)
    short.before_model(state2)
    assert len(state2.messages) == 3


def test_summarization_without_backend():
    middleware = SummarizationMiddleware(trigger_tokens=1, keep_messages=1, summarizer=lambda msgs: "S")
    state = AgentState(messages=[HumanMessage(content="a"), AIMessage(content="b"), HumanMessage(content="c")])
    middleware.before_model(state)
    assert state.messages[0].content == "[上下文摘要]\nS"


def test_tool_output_slim_offload():
    backend = MemoryBackend()
    middleware = ToolOutputSlimMiddleware(backend, max_chars=30, preview_chars=8)
    state = AgentState()
    result = middleware.wrap_tool_call(state, tc("1", "dump", {}), lambda call: __import__("mini_deepagents.types", fromlist=["ToolResult"]).ToolResult("A" * 50))
    assert result.content.startswith("[output offloaded] 50 chars -> /artifacts/dump-")
    assert "--- head ---" in result.content and "--- tail ---" in result.content
    assert result.metadata["offloaded_to"] in backend.list_files()
    assert len(middleware.offloaded_paths) == 1


def test_tool_output_slim_keeps_short_and_error():
    backend = MemoryBackend()
    middleware = ToolOutputSlimMiddleware(backend, max_chars=100)
    short = middleware.wrap_tool_call(AgentState(), tc("1", "t", {}), lambda call: __import__("mini_deepagents.types", fromlist=["ToolResult"]).ToolResult("short"))
    assert short.content == "short"
    assert backend.list_files() == []
    from mini_deepagents.types import ToolResult

    error = middleware.wrap_tool_call(AgentState(), tc("2", "t", {}), lambda call: ToolResult("E" * 500, is_error=True))
    assert error.content == "E" * 500
    assert backend.list_files() == []


def test_planning_write_todos_validation_and_state():
    middleware = PlanningMiddleware()
    state = AgentState()
    assert middleware.wrap_tool_call(state, tc("1", "write_todos", {"todos": []}), lambda c: None).is_error
    bad = middleware.wrap_tool_call(state, tc("2", "write_todos", {"todos": [{"content": "x", "status": "bad"}]}), lambda c: None)
    assert bad.is_error and "invalid status" in bad.content
    ok = middleware.wrap_tool_call(
        state,
        tc("3", "write_todos", {"todos": [{"content": "step", "status": "in_progress"}, {"content": "next", "status": "pending"}]}),
        lambda c: None,
    )
    assert ok.content == "updated 2 todos"
    assert state.todos[0]["status"] == "in_progress"


def test_planning_gate_blocks_then_allows():
    backend = MemoryBackend()
    middleware = PlanningMiddleware(enforce_gate=True)
    state = AgentState()
    blocked = middleware.wrap_tool_call(state, tc("1", "write_file", {"file_path": "/a", "content": "x"}), lambda c: "should not run")
    assert blocked.is_error and blocked.metadata["blocked_by_plan_gate"] is True
    assert middleware.blocked_calls == ["write_file"]
    middleware.wrap_tool_call(state, tc("2", "write_todos", {"todos": [{"content": "do", "status": "in_progress"}]}), lambda c: None)
    allowed = middleware.wrap_tool_call(state, tc("3", "write_file", {"file_path": "/a", "content": "x"}), lambda c: "ran")
    assert allowed == "ran"
    assert middleware.blocked_calls == ["write_file"]


def test_planning_gate_non_mutating_and_disabled():
    middleware = PlanningMiddleware(enforce_gate=True)
    assert middleware.wrap_tool_call(AgentState(), tc("1", "ls", {}), lambda c: "listed") == "listed"
    disabled = PlanningMiddleware(enforce_gate=False)
    assert disabled.wrap_tool_call(AgentState(), tc("2", "write_file", {}), lambda c: "ran") == "ran"


def test_planning_exposes_write_todos_tool():
    middleware = PlanningMiddleware()

    class Req:
        system_prompt = ""
        messages = []
        tools = []

    req = middleware.modify_request(AgentState(), Req())
    assert [tool.name for tool in req.tools] == ["write_todos"]
    middleware.modify_request(AgentState(), req)
    assert len(req.tools) == 1


def test_subagent_registration_and_validation():
    parent = MiniDeepAgent(model=ScriptedModel([]), backend=MemoryBackend())
    with pytest.raises(ValueError):
        SubAgentMiddleware(parent, [SubAgentSpec("a", "d"), SubAgentSpec("a", "d2")])
    mw = SubAgentMiddleware(parent, [SubAgentSpec("research", "r")])
    assert list(mw.specs) == ["general-purpose", "research"]
    result = mw.wrap_tool_call(AgentState(), tc("1", "task", {"description": "x", "subagent_type": "missing"}), lambda c: None)
    assert result.is_error and "unknown subagent_type" in result.content
    empty = mw.wrap_tool_call(AgentState(), tc("2", "task", {"description": "  ", "subagent_type": "research"}), lambda c: None)
    assert empty.is_error and "description is required" in empty.content


def test_subagent_task_tool_schema():
    parent = MiniDeepAgent(model=ScriptedModel([]), backend=MemoryBackend())
    mw = SubAgentMiddleware(parent, [SubAgentSpec("research", "读资料")])

    class Req:
        system_prompt = ""
        messages = []
        tools = []

    req = mw.modify_request(AgentState(), Req())
    assert [tool.name for tool in req.tools] == ["task"]
    assert "research" in req.tools[0].description
    assert "subagent_type" in req.tools[0].parameters["properties"]


def test_subagent_isolated_context():
    backend = MemoryBackend(files={"/notes.md": "重要资料"})
    parent_model = ScriptedModel(
        [
            ModelResponse(tool_calls=[tc("1", "task", {"description": "读资料", "subagent_type": "research"})]),
            ModelResponse(content="父代理汇总"),
        ]
    )
    child_model = ScriptedModel(
        [
            ModelResponse(tool_calls=[tc("2", "read_file", {"file_path": "/notes.md"})]),
            ModelResponse(content="子代理结论"),
        ]
    )
    parent = MiniDeepAgent(model=parent_model, backend=backend)
    mw = SubAgentMiddleware(parent, [SubAgentSpec("research", "读资料", system_prompt="你是研究员", mode="isolated", model=child_model)])
    parent.middleware = [mw]
    result = parent.invoke("父任务")
    assert result.final_text == "父代理汇总"
    run = mw.runs[0]
    assert run["mode"] == "isolated"
    assert run["child_saw"] == ["读资料"]
    assert run["parent_message_count"] == 2
    assert run["result"] == "子代理结论"
    assert child_model.requests[0].system_prompt == "你是研究员"
    tool_message = [m for m in result.messages if m.role == "tool"][0]
    assert tool_message.content == "子代理结论"


def test_subagent_fork_inherits_parent_messages():
    backend = MemoryBackend()
    parent_model = ScriptedModel(
        [
            ModelResponse(tool_calls=[tc("1", "task", {"description": "基于上文继续", "subagent_type": "forker"})]),
            ModelResponse(content="父代理完成"),
        ]
    )
    child_model = ScriptedModel([ModelResponse(content="子代理基于父上下文完成")])
    parent = MiniDeepAgent(model=parent_model, backend=backend)
    mw = SubAgentMiddleware(parent, [SubAgentSpec("forker", "继承上下文", mode="fork", model=child_model)])
    parent.middleware = [mw]
    parent.invoke("父任务背景", system_prompt="父系统提示")
    run = mw.runs[0]
    assert run["mode"] == "fork"
    assert run["child_saw"] == ["父任务背景", "基于上文继续"]
    assert child_model.requests[0].system_prompt == "父系统提示"
    assert any(m.content == "父任务背景" for m in child_model.requests[0].messages)


def test_parse_skill_md_valid_and_invalid():
    text = "---\nname: demo\ndescription: 演示技能\n---\n步骤一\n"
    parsed = parse_skill_md(text, "/skills/demo/SKILL.md", "builtin")
    assert parsed["name"] == "demo"
    assert parsed["body"] == "步骤一"
    assert parsed["path"] == "/skills/demo/SKILL.md"
    assert parse_skill_md("no frontmatter", "/skills/demo/SKILL.md") is None
    assert parse_skill_md("---\nname: other\ndescription: x\n---\nbody", "/skills/demo/SKILL.md") is None
    assert parse_skill_md("---\nname: demo\n---\nbody", "/skills/demo/SKILL.md") is None


def test_load_skills_override_and_warnings():
    backend = MemoryBackend(
        files={
            "/builtin/demo/SKILL.md": "---\nname: demo\ndescription: 内置\n---\n旧正文",
            "/user/demo/SKILL.md": "---\nname: demo\ndescription: 用户版\n---\n新正文",
            "/user/bad/SKILL.md": "---\nname: wrong\ndescription: x\n---\nbody",
            "/user/nested/deep/SKILL.md": "---\nname: deep\ndescription: x\n---\nbody",
        }
    )
    skills, warnings = load_skills(backend, ["/builtin/", "/user/"])
    assert len(skills) == 1
    assert skills[0].description == "用户版"
    assert skills[0].body == "新正文"
    assert any("invalid frontmatter" in w for w in warnings)
    assert len(warnings) == 1


def test_skills_middleware_catalog_and_pinned():
    backend = MemoryBackend(
        files={"/skills/demo/SKILL.md": "---\nname: demo\ndescription: 演示技能\n---\n完整步骤正文"}
    )
    mw = SkillsMiddleware(backend, ["/skills/"])
    state = AgentState()
    mw.before_agent(state)

    class Req:
        system_prompt = "基础提示"
        messages = []
        tools = []

    req = mw.modify_request(state, Req())
    assert "## Skills System" in req.system_prompt
    assert "- demo: 演示技能 (path: /skills/demo/SKILL.md)" in req.system_prompt
    assert "完整步骤正文" not in req.system_prompt
    assert req.messages == []
    state.pinned_skills = ["demo"]
    req2 = mw.modify_request(state, Req())
    assert len(req2.messages) == 1
    assert '<skill name="demo" path="/skills/demo/SKILL.md">' in req2.messages[0].content
    assert "完整步骤正文" in req2.messages[0].content
    req2.messages[0].extra_skill = "demo"
    req3 = mw.modify_request(state, req2)
    assert len(req3.messages) == 1


def test_strip_html_comments_and_memory_injection():
    assert strip_html_comments("a<!-- hidden -->b") == "ab"
    backend = MemoryBackend(files={"/AGENTS.md": "# 记忆\n回答用中文\n<!-- 注释 -->", "/sub/AGENTS.md": "先读 README"})
    mw = MemoryMiddleware(backend, ["/AGENTS.md", "/sub/AGENTS.md", "/missing.md"])
    state = AgentState()
    mw.before_agent(state)
    assert set(state.memory_contents) == {"/AGENTS.md", "/sub/AGENTS.md"}
    assert "注释" not in state.memory_contents["/AGENTS.md"]

    class Req:
        system_prompt = "sys"
        messages = []
        tools = []

    req = mw.modify_request(state, Req())
    assert "<agent_memory>" in req.system_prompt
    assert "回答用中文" in req.system_prompt
    assert '<file path="/sub/AGENTS.md">' in req.system_prompt
    req2 = mw.modify_request(state, req)
    assert req2.system_prompt.count("<agent_memory>") == 1


def test_rubric_satisfied_and_needs_revision():
    verdicts = [GraderVerdict("satisfied")]

    def grader(rubric, messages):
        return verdicts.pop(0)

    mw = RubricMiddleware("必须包含风险", grader, max_iterations=2)
    state = AgentState(messages=[AIMessage(content="包含风险")])
    mw.after_agent(state, state.messages[-1])
    assert state.extra["rubric_result"] == "satisfied"
    assert state.continue_loop is False
    assert state.messages[-1].content == "包含风险"

    verdicts[:] = [GraderVerdict("needs_revision", "缺少风险"), GraderVerdict("satisfied")]
    state2 = AgentState(messages=[HumanMessage(content="写报告"), AIMessage(content="初稿")])
    mw.after_agent(state2, state2.messages[-1])
    assert state2.continue_loop is True
    assert state2.messages[-1].content.startswith("[Rubric feedback] 缺少风险")
    state2.messages.append(AIMessage(content="修订稿"))
    mw.after_agent(state2, state2.messages[-1])
    assert state2.continue_loop is False
    assert state2.extra["rubric_result"] == "satisfied"
    assert state2.extra["rubric_iteration"] == 2
    assert len(state2.extra["rubric_history"]) == 2


def test_rubric_max_iterations_and_failed():
    def grader(rubric, messages):
        return GraderVerdict("failed", "不通过")

    mw = RubricMiddleware("x", grader, max_iterations=1)
    state = AgentState(messages=[AIMessage(content="x")])
    mw.after_agent(state, state.messages[-1])
    assert state.extra["rubric_result"] == "failed"
    state2 = AgentState(messages=[AIMessage(content="x")], extra={"rubric_iteration": 1})
    mw.after_agent(state2, state2.messages[-1])
    assert state2.extra["rubric_result"] == "max_iterations_reached"