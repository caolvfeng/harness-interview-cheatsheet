"""Lead Agent 装配与运行：中间件链、状态图、工具循环、审批中断与恢复。

对应真实 DeerFlow 的 agents/lead_agent/agent.py::make_lead_agent / assemble_lead_agent，
以及 factory.py、thread_state.py 和 agents/middlewares/*。
离线版把「装配」和「一次 run 的会话对象」分开：
- LeadAgent 是可复用的装配定义（模型、工具、中间件、沙箱 provider、checkpointer）
- 每次 run / resume 创建独立的 _Session，避免并发 run 互相污染
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .approvals import ApprovalManager, ApprovalPolicy
from .context import ContextBudget, ContextCompactor, CompactionReport
from .graph import END, START, InMemoryCheckpointer, StateGraph, append_list, merge_dict
from .memory import MemoryManager
from .messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
    add_messages,
    estimate_tokens,
    messages_to_dicts,
)
from .models import ModelError
from .sandbox import LocalVirtualSandboxProvider, SandboxProvider, SandboxLease, VirtualSandbox
from .skills import SkillCatalog, seed_default_skills
from .subagents import SubagentExecutor
from .tools import ToolRegistry, ToolResult

SYSTEM_MESSAGE_ID = "sys-base"
RUNTIME_DATA_TAG = "runtime_data"


@dataclass
class AgentConfig:
    name: str = "lead-agent"
    system_prompt: str = "你是 DeerFlow mini 的 lead agent。先理解目标，再在必要时调用工具，最后给出有证据的回答。"
    max_turns: int = 8
    user_id: str = "user-1"
    enable_memory: bool = True
    enable_skills: bool = True
    interactive: bool = True
    recursion_limit: int = 12

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "max_turns": self.max_turns,
            "user_id": self.user_id,
            "enable_memory": self.enable_memory,
            "enable_skills": self.enable_skills,
            "interactive": self.interactive,
            "recursion_limit": self.recursion_limit,
        }


@dataclass
class AgentAssembly:
    name: str
    model: str
    prompt_chars: int
    tools: list[dict[str, Any]]
    middlewares: list[str]
    skills: list[str]
    policies: dict[str, Any]
    descriptor_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "model": self.model,
            "prompt_chars": self.prompt_chars,
            "tools": copy.deepcopy(self.tools),
            "middlewares": list(self.middlewares),
            "skills": list(self.skills),
            "policies": copy.deepcopy(self.policies),
            "descriptor_hash": self.descriptor_hash,
        }


@dataclass
class AgentRunResult:
    status: str
    thread_id: str
    run_id: str
    output: str
    checkpoint_id: str | None
    messages: list[BaseMessage]
    state: dict[str, Any]
    trace: list[dict[str, Any]]
    usage: dict[str, int]
    interrupts: list[dict[str, Any]] = field(default_factory=list)
    error: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "thread_id": self.thread_id,
            "run_id": self.run_id,
            "output": self.output,
            "checkpoint_id": self.checkpoint_id,
            "messages": messages_to_dicts(self.messages),
            "trace": copy.deepcopy(self.trace),
            "usage": dict(self.usage),
            "interrupts": copy.deepcopy(self.interrupts),
            "error": copy.deepcopy(self.error),
        }


def sum_usage(left: dict[str, Any], right: dict[str, Any] | None) -> dict[str, Any]:
    merged = {k: int(v) for k, v in (left or {}).items()}
    for key, value in (right or {}).items():
        merged[key] = int(merged.get(key, 0)) + int(value)
    return merged


class Middleware:
    name = "middleware"
    description = ""

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, {}


class ThreadDataMiddleware(Middleware):
    name = "ThreadDataMiddleware"
    description = "初始化 workspace/uploads/outputs 线程目录"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        dirs = state.get("thread_data") or {
            "workspace": "/mnt/user-data/workspace",
            "uploads": "/mnt/user-data/uploads",
            "outputs": "/mnt/user-data/outputs",
        }
        return {"thread_data": dirs}, {"dirs": sorted(dirs.values())}


class UploadsMiddleware(Middleware):
    name = "UploadsMiddleware"
    description = "扫描 uploads 目录并注入文件清单"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        uploads: list[dict[str, Any]] = []
        if session.sandbox is not None:
            for entry in session.sandbox.list_dir("/mnt/user-data/uploads"):
                if entry["type"] == "file":
                    path = f"/mnt/user-data/uploads/{entry['name']}"
                    uploads.append({"name": entry["name"], "path": path, "chars": len(session.sandbox.read_file(path))})
        return {"uploads": uploads}, {"count": len(uploads)}


class SandboxMiddleware(Middleware):
    name = "SandboxMiddleware"
    description = "获取/复用线程沙箱租约"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        info = {
            "provider": session.agent.sandbox_provider.__class__.__name__,
            "lease_id": session.lease.lease_id if session.lease else None,
            "thread_id": session.thread_id,
        }
        return {"sandbox": info}, info


class SummarizationMiddleware(Middleware):
    name = "SummarizationMiddleware"
    description = "超过 token 预算时压缩较早消息"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        compacted, report = session.compactor.compact(payload["model_messages"])
        payload["model_messages"] = compacted
        if report.summarized:
            return {"context_reports": [report.to_dict()]}, {
                "before": report.before_tokens,
                "after": report.after_tokens,
                "dropped": report.dropped_messages,
            }
        return {}, {"before": report.before_tokens, "after": report.after_tokens, "dropped": 0}


class TitleMiddleware(Middleware):
    name = "TitleMiddleware"
    description = "没有标题时从首条用户消息派生"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if state.get("title"):
            return {}, {"title": state["title"], "created": False}
        human = next((m.content for m in state.get("messages", []) if isinstance(m, HumanMessage)), "")
        snippet = " ".join(human.split())
        title = (snippet[:20] + "…") if len(snippet) > 20 else (snippet or "新对话")
        return {"title": title}, {"title": title, "created": True}


class TodoListMiddleware(Middleware):
    name = "TodoListMiddleware"
    description = "维护 todos 列表（plan mode）"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        todos = list(state.get("todos") or [])
        return ({} if "todos" in state else {"todos": todos}), {"count": len(todos)}


class ViewImageMiddleware(Middleware):
    name = "ViewImageMiddleware"
    description = "统计多模态图片引用"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        images = [
            m.id for m in state.get("messages", [])
            if m.metadata.get("image") or m.metadata.get("content_type", "").startswith("image/")
        ]
        return {}, {"images": len(images)}


class ClarificationMiddleware(Middleware):
    name = "ClarificationMiddleware"
    description = "按交互策略决定是否允许 ask_clarification"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, {"interactive": session.interactive, "clarification_enabled": session.interactive}


class TokenUsageMiddleware(Middleware):
    name = "TokenUsageMiddleware"
    description = "记录本轮估算上下文 token"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        tokens = sum(estimate_tokens(m.content) for m in payload["model_messages"])
        return {}, {"estimated_context_tokens": tokens}


class MemoryMiddleware(Middleware):
    name = "MemoryMiddleware"
    description = "检索用户长期记忆并作为 user-role 数据注入"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if not session.agent.config.enable_memory or session.agent.memory is None:
            return {}, {"enabled": False, "hits": 0}
        human = next((m.content for m in reversed(state.get("messages", [])) if isinstance(m, HumanMessage)), "")
        block = session.agent.memory.build_context_block(session.user_id, human, k=3)
        if block:
            payload.setdefault("data_blocks", []).append(block)
        hits = block.count("- [mem-")
        return {}, {"enabled": True, "hits": hits}


class SkillActivationMiddleware(Middleware):
    name = "SkillActivationMiddleware"
    description = "挂载 skills catalog，并记录已激活技能"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if not session.agent.config.enable_skills or session.skills is None:
            return {}, {"enabled": False}
        payload["skills_catalog"] = session.skills.prompt_section()
        payload["active_skill_instructions"] = [
            f'<skill name="{name}">\n{session.skills.view(name).body}\n</skill>'
            for name in session.skills.active
        ]
        return {}, {"catalog_size": len(session.skills.names()), "active": session.skills.active}


class ToolOutputBudgetMiddleware(Middleware):
    name = "ToolOutputBudgetMiddleware"
    description = "工具输出按头尾保留裁剪"

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, {"max_chars": session.compactor.budget.tool_output_max_chars}


class LoopDetectionMiddleware(Middleware):
    name = "LoopDetectionMiddleware"
    description = "检测重复工具调用签名，超过阈值时阻断"

    def __init__(self, max_repeats: int = 3) -> None:
        self.max_repeats = max_repeats
        self._seen: dict[tuple[str, str], int] = {}

    def pre_model(self, session: "_Session", state: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, {"max_repeats": self.max_repeats}


def default_middlewares() -> list[Middleware]:
    return [
        ThreadDataMiddleware(),
        UploadsMiddleware(),
        SandboxMiddleware(),
        SummarizationMiddleware(),
        TitleMiddleware(),
        TodoListMiddleware(),
        ViewImageMiddleware(),
        ClarificationMiddleware(),
        TokenUsageMiddleware(),
        MemoryMiddleware(),
        SkillActivationMiddleware(),
        ToolOutputBudgetMiddleware(),
    ]


@dataclass
class _Session:
    agent: "LeadAgent"
    thread_id: str
    run_id: str
    user_id: str
    interactive: bool
    lease: SandboxLease | None
    sandbox: VirtualSandbox | None
    skills: SkillCatalog | None
    compactor: ContextCompactor
    event_sink: Callable[[str, dict[str, Any], str], None] | None
    iteration: int = 0
    approval_decisions: dict[str, str] = field(default_factory=dict)

    def emit(self, event_type: str, data: dict[str, Any], namespace: str = "root") -> None:
        if self.event_sink is not None:
            self.event_sink(event_type, data, namespace)


class LeadAgent:
    def __init__(
        self,
        *,
        config: AgentConfig | None = None,
        model: Any = None,
        registry: ToolRegistry | None = None,
        sandbox_provider: SandboxProvider | None = None,
        compactor: ContextCompactor | None = None,
        approvals: ApprovalManager | None = None,
        subagents: SubagentExecutor | None = None,
        memory: MemoryManager | None = None,
        middlewares: list[Middleware] | None = None,
        checkpointer: InMemoryCheckpointer | None = None,
        auto_seed_skills: bool = True,
    ) -> None:
        self.config = config or AgentConfig()
        self.model = model
        if self.model is None:
            raise ValueError("LeadAgent 需要 model")
        self.registry = registry or ToolRegistry()
        self.sandbox_provider = sandbox_provider or LocalVirtualSandboxProvider(seed=seed_default_skills)
        self.compactor = compactor or ContextCompactor(ContextBudget())
        self.approvals = approvals or ApprovalManager()
        self.subagents = subagents or SubagentExecutor()
        self.memory = memory
        self.middlewares = middlewares if middlewares is not None else default_middlewares()
        self.checkpointer = checkpointer or InMemoryCheckpointer()
        self.auto_seed_skills = auto_seed_skills

    # ---- assembly ------------------------------------------------------
    def assembly(self, sandbox: VirtualSandbox | None = None) -> AgentAssembly:
        tools = [
            {
                "name": name,
                "source": self.registry._tools[name].source,
                "signature_hash": self.registry._tools[name].signature_hash(),
                "requires_approval": self.registry._tools[name].requires_approval,
                "deferred": self.registry._tools[name].deferred,
            }
            for name in self.registry.names(include_deferred=True)
        ]
        skills = sorted(sandbox.files) if sandbox is not None else []
        skill_names = sorted({p.split("/")[3] for p in skills if p.startswith("/mnt/skills/") and p.endswith("/SKILL.md") and p.count("/") == 4})
        policies = {
            "max_turns": self.config.max_turns,
            "context_budget": self.compactor.budget.to_dict(),
            "recursion_limit": self.config.recursion_limit,
            "approvals": {
                "always_require": sorted(self.approvals.policy.always_require),
                "require_shell_rm": self.approvals.policy.require_shell_rm,
            },
            "subagents": self.subagents.budget.to_dict(),
        }
        descriptor = {
            "name": self.config.name,
            "model": getattr(self.model, "name", self.model.__class__.__name__),
            "prompt": self.config.system_prompt,
            "tools": tools,
            "middlewares": [m.name for m in self.middlewares],
            "skills": skill_names,
            "policies": policies,
        }
        digest = hashlib.sha256(json.dumps(descriptor, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        return AgentAssembly(
            name=self.config.name,
            model=descriptor["model"],
            prompt_chars=len(self.config.system_prompt),
            tools=tools,
            middlewares=descriptor["middlewares"],
            skills=skill_names,
            policies=policies,
            descriptor_hash=digest,
        )

    # ---- session / graph ----------------------------------------------
    def _new_session(
        self,
        thread_id: str,
        run_id: str,
        user_id: str,
        interactive: bool,
        event_sink: Callable[[str, dict[str, Any], str], None] | None,
        *,
        reuse_active_lease: bool = False,
    ) -> _Session:
        lease = None
        if reuse_active_lease and hasattr(self.sandbox_provider, "active_lease"):
            lease = self.sandbox_provider.active_lease(thread_id)
        if lease is None:
            lease = self.sandbox_provider.acquire(thread_id)
        sandbox = lease.sandbox
        if self.auto_seed_skills and not any(p.startswith("/mnt/skills/") and p.endswith("/SKILL.md") for p in sandbox.files):
            seed_default_skills(sandbox)
        skills = SkillCatalog(sandbox) if self.config.enable_skills else None
        compactor = ContextCompactor(self.compactor.budget)
        return _Session(
            agent=self,
            thread_id=thread_id,
            run_id=run_id,
            user_id=user_id,
            interactive=interactive,
            lease=lease,
            sandbox=sandbox,
            skills=skills,
            compactor=compactor,
            event_sink=event_sink,
        )

    def _make_graph(self, session: _Session):
        graph = StateGraph(
            {
                "messages": add_messages,
                "thread_data": None,
                "uploads": None,
                "sandbox": None,
                "title": None,
                "todos": None,
                "artifacts": None,
                "viewed_images": None,
                "active_skills": None,
                "goal": None,
                "approval_decisions": None,
                "usage": sum_usage,
                "trace": append_list,
                "context_reports": append_list,
                "uploads": None,
            }
        )

        def prepare(state: dict[str, Any]) -> dict[str, Any]:
            session.emit("node.started", {"node": "prepare"})
            patch: dict[str, Any] = {
                "thread_data": {
                    "workspace": "/mnt/user-data/workspace",
                    "uploads": "/mnt/user-data/uploads",
                    "outputs": "/mnt/user-data/outputs",
                },
                "todos": list(state.get("todos") or []),
                "artifacts": list(state.get("artifacts") or []),
                "viewed_images": dict(state.get("viewed_images") or {}),
                "active_skills": list(state.get("active_skills") or []),
                "goal": state.get("goal") or {"status": "active", "condition": "", "evidence": []},
            }
            # 斜杠命令激活技能
            if session.skills is not None:
                human = next((m.content for m in reversed(state.get("messages", [])) if isinstance(m, HumanMessage)), "")
                activation = session.skills.handle_slash(human.strip())
                if activation:
                    patch["active_skills"] = sorted(set(patch["active_skills"]) | {activation["name"]})
            session.emit("node.finished", {"node": "prepare"})
            return patch

        def agent_node(state: dict[str, Any]) -> dict[str, Any]:
            session.iteration += 1
            iteration = session.iteration
            session.emit("node.started", {"node": "agent", "iteration": iteration})
            if state.get("__error__"):
                return {}
            payload: dict[str, Any] = {
                "model_messages": list(state.get("messages") or []),
                "data_blocks": [],
                "skills_catalog": "",
            }
            trace_entries: list[dict[str, Any]] = []
            patch: dict[str, Any] = {}
            for mw in session.agent.middlewares:
                mw_patch, detail = mw.pre_model(session, state, payload)
                trace_entries.append({"iteration": iteration, "middleware": mw.name, "detail": detail})
                for key, value in mw_patch.items():
                    if key == "context_reports":
                        patch.setdefault("context_reports", []).extend(value)
                    elif key == "todos":
                        patch["todos"] = value
                    else:
                        patch[key] = value

            model_messages = list(payload["model_messages"])
            # 重建 system message：base prompt + skills catalog（不污染持久化 state）
            base_sys = SystemMessage(
                content=session.agent.config.system_prompt
                + ("\n\n" + payload["skills_catalog"] if payload.get("skills_catalog") else "")
                + ("\n\n" + "\n".join(payload["active_skill_instructions"]) if payload.get("active_skill_instructions") else ""),
                id=SYSTEM_MESSAGE_ID,
                metadata={"kind": "system_rendered"},
            )
            rest = [m for m in model_messages if not (isinstance(m, SystemMessage) and m.id == SYSTEM_MESSAGE_ID)]
            model_messages = [base_sys, *rest]
            if payload.get("data_blocks"):
                data_msg = HumanMessage(
                    content=f"<{RUNTIME_DATA_TAG}>\n" + "\n".join(payload["data_blocks"]) + f"\n</{RUNTIME_DATA_TAG}>",
                    id=f"runtime-data-{iteration}",
                    metadata={"kind": "memory_context"},
                )
                model_messages = [base_sys, data_msg, *rest]

            tool_defs = [t for t in session.agent.registry.schemas(include_deferred=False)]
            try:
                reply = session.agent.model.call(model_messages, tool_defs)
            except ModelError as exc:
                error = exc.to_dict()
                session.emit("node.finished", {"node": "agent", "error": error["code"]})
                return {
                    "trace": trace_entries,
                    "__error__": error,
                    "usage": {"model_calls": 1, "input_tokens": 0, "output_tokens": 0},
                }
            usage = reply.usage or {}
            usage_delta = {
                "model_calls": 1,
                "input_tokens": int(usage.get("input_tokens", 0)),
                "output_tokens": int(usage.get("output_tokens", 0)),
            }
            session.emit(
                "message.created",
                {"role": "assistant", "content": reply.content[:300], "tool_calls": [c.to_dict() for c in reply.tool_calls]},
            )
            session.emit("node.finished", {"node": "agent", "iteration": iteration})
            return {"messages": [reply], "trace": trace_entries, "usage": usage_delta, **patch}

        def tools_node(state: dict[str, Any]) -> dict[str, Any]:
            session.emit("node.started", {"node": "tools"})
            run_id = state.get("run_id") or session.run_id
            assistant = next(
                (m for m in reversed(state.get("messages", [])) if isinstance(m, AIMessage)),
                None,
            )
            if assistant is None or not assistant.tool_calls:
                return {}
            calls: list[ToolCall] = assistant.tool_calls
            approval_states: dict[str, str] = {}
            pending: list[dict[str, Any]] = []
            for call in calls:
                tool_flag = False
                try:
                    tool_flag = session.agent.registry.get(call.name).requires_approval
                except Exception:
                    pass
                status, request = session.agent.approvals.check(
                    run_id=run_id,
                    thread_id=session.thread_id,
                    tool_call_id=call.id,
                    tool_name=call.name,
                    args=call.args,
                    tool_flag=tool_flag,
                )
                approval_states[call.id] = status
                if status == "pending" and request is not None:
                    pending.append(request.to_dict())
            if pending:
                interrupt = {
                    "reason": "approval_required",
                    "requests": pending,
                    "pending_tool_call_ids": [p["tool_call_id"] for p in pending],
                }
                session.emit("approval.required", {"requests": pending})
                return {"__interrupt__": interrupt}
            decision_patch = dict(state.get("approval_decisions") or {})
            decision_patch.update(approval_states)

            tool_messages: list[ToolMessage] = []
            trace_entries: list[dict[str, Any]] = []
            artifacts = list(state.get("artifacts") or [])
            for call in calls:
                session.emit("tool.started", {"tool": call.name, "call_id": call.id, "args": copy.deepcopy(call.args)})
                approval_state = approval_states.get(call.id, "not_required")
                if call.name == "ask_clarification" and not session.interactive:
                    result = ToolResult.fail(
                        {"code": "clarification_disabled", "message": "当前为非交互 run，禁止 ask_clarification", "retryable": False}
                    )
                elif approval_state == "denied":
                    result = ToolResult.fail(
                        {"code": "approval_denied", "message": f"用户拒绝执行工具 {call.name}", "retryable": False}
                    )
                else:
                    approval_arg = "approved" if approval_state in ("approved", "pending") else None
                    result = session.agent.registry.invoke(
                        call.name, call.args, session, call_id=f"{run_id}:{call.id}", approval=approval_arg
                    )
                content = result.content if result.ok else json.dumps(result.error, ensure_ascii=False, sort_keys=True)
                tool_message = ToolMessage(
                    content=content,
                    tool_call_id=call.id,
                    name=call.name,
                    id=f"tool-{call.id}",
                    is_error=not result.ok,
                    metadata={"source": result.meta.get("source"), "approval": approval_state},
                )
                clipped, clip_info = session.compactor.clip_tool_message(tool_message)
                if clip_info["truncated"]:
                    trace_entries.append(
                        {"iteration": session.iteration, "middleware": "ToolOutputBudgetMiddleware", "detail": {"tool": call.name, **clip_info}}
                    )
                tool_messages.append(clipped)
                if result.ok:
                    for token in result.content.split():
                        if token.startswith("/mnt/user-data/outputs/") and token not in artifacts:
                            artifacts.append(token.strip(".,;\"'>"))
                session.emit(
                    "tool.finished",
                    {"tool": call.name, "call_id": call.id, "ok": result.ok, "error": result.error, "chars": len(content)},
                )
            session.emit("node.finished", {"node": "tools"})
            return {
                "messages": tool_messages,
                "trace": trace_entries,
                "artifacts": artifacts,
                "approval_decisions": decision_patch,
            }

        def route_after_agent(state: dict[str, Any]) -> str:
            if state.get("__error__"):
                return END
            last = next((m for m in reversed(state.get("messages", [])) if isinstance(m, AIMessage)), None)
            if last is not None and last.tool_calls:
                return "tools"
            return END

        graph.add_edge(START, "prepare")
        graph.add_edge("prepare", "agent")
        graph.add_node("prepare", prepare)
        graph.add_node("agent", agent_node)
        graph.add_node("tools", tools_node)
        graph.add_conditional_edges("agent", route_after_agent, {"tools": "tools", END: END})
        graph.add_edge("tools", "agent")
        return graph.compile(checkpointer=self.checkpointer, recursion_limit=self.config.recursion_limit)

    def _result_from_state(
        self,
        session: _Session,
        state: dict[str, Any],
        *,
        status: str | None = None,
        error: dict[str, Any] | None = None,
        interrupts: list[dict[str, Any]] | None = None,
    ) -> AgentRunResult:
        messages = list(state.get("messages") or [])
        last_ai = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
        output = last_ai.content if last_ai is not None and not last_ai.tool_calls else ""
        interrupt_obj = state.get("__interrupt__")
        derived_status = status or ("interrupted" if interrupt_obj else "failed" if state.get("__error__") else "completed")
        cp = self.checkpointer.get(session.thread_id)
        return AgentRunResult(
            status=derived_status,
            thread_id=session.thread_id,
            run_id=session.run_id,
            output=output,
            checkpoint_id=cp.checkpoint_id if cp else None,
            messages=messages,
            state=copy.deepcopy(state),
            trace=copy.deepcopy(list(state.get("trace") or [])),
            usage=dict(state.get("usage") or {}),
            interrupts=copy.deepcopy(interrupts if interrupts is not None else ([interrupt_obj] if interrupt_obj else [])),
            error=copy.deepcopy(error if error is not None else state.get("__error__")),
        )

    def run(
        self,
        thread_id: str,
        user_message: str,
        *,
        run_id: str = "run-1",
        user_id: str | None = None,
        event_sink: Callable[[str, dict[str, Any], str], None] | None = None,
        interactive: bool | None = None,
    ) -> AgentRunResult:
        uid = user_id or self.config.user_id
        is_interactive = self.config.interactive if interactive is None else interactive
        session = self._new_session(thread_id, run_id, uid, is_interactive, event_sink)
        graph = self._make_graph(session)
        initial_state = {
            "messages": [
                SystemMessage(content=self.config.system_prompt, id=SYSTEM_MESSAGE_ID, metadata={"kind": "system_base"}),
                HumanMessage(content=user_message, id=f"human-{run_id}", metadata={"kind": "user_input"}),
            ],
            "run_id": run_id,
            "user_id": uid,
            "todos": [],
            "artifacts": [],
            "viewed_images": {},
            "active_skills": [],
            "usage": {"model_calls": 0, "input_tokens": 0, "output_tokens": 0},
        }
        final_state: dict[str, Any] = {}
        for event in graph.stream(initial_state, {"configurable": {"thread_id": thread_id}}):
            if event["event"] == "node_start":
                session.emit("graph.node.started", {"node": event["node"]})
            elif event["event"] == "node_end":
                session.emit("graph.node.finished", {"node": event["node"], "next": event.get("next"), "status": event.get("status")})
            elif event["event"] == "graph_end":
                final_state = event["state"]
        result = self._result_from_state(session, final_state)
        if result.status != "interrupted":
            self.sandbox_provider.release(thread_id)
        return result

    def resume(
        self,
        thread_id: str,
        decisions: list[dict[str, Any]] | None = None,
        *,
        user_id: str | None = None,
        event_sink: Callable[[str, dict[str, Any], str], None] | None = None,
        interactive: bool | None = None,
    ) -> AgentRunResult:
        cp = self.checkpointer.get(thread_id)
        if cp is None:
            raise KeyError(f"线程没有可恢复 checkpoint：{thread_id}")
        state_before = copy.deepcopy(cp.state)
        run_id = state_before.get("run_id") or "run-resume"
        uid = user_id or self.config.user_id
        is_interactive = self.config.interactive if interactive is None else interactive
        session = self._new_session(thread_id, run_id, uid, is_interactive, event_sink, reuse_active_lease=True)
        graph = self._make_graph(session)
        decision_map: dict[str, str] = {}
        for decision in decisions or []:
            request_id = decision.get("request_id")
            verdict = decision.get("decision", decision.get("status", "approved"))
            if request_id:
                self.approvals.store.decide(
                    request_id,
                    verdict,
                    decided_by=decision.get("decided_by", "user"),
                    reason=decision.get("reason", ""),
                )
                req = self.approvals.store.get(request_id)
                decision_map[req.tool_call_id] = verdict
        resume_payload = {"approval_decisions": decision_map}
        final_state: dict[str, Any] = {}
        for event in graph.stream(
            None,
            {"configurable": {"thread_id": thread_id}, "resume": resume_payload},
        ):
            if event["event"] == "node_start":
                session.emit("graph.node.started", {"node": event["node"]})
            elif event["event"] == "node_end":
                session.emit("graph.node.finished", {"node": event["node"], "next": event.get("next"), "status": event.get("status")})
            elif event["event"] == "graph_end":
                final_state = event["state"]
        result = self._result_from_state(session, final_state)
        if result.status != "interrupted":
            self.sandbox_provider.release(thread_id)
        return result


def build_lead_agent(
    *,
    model: Any,
    model_name: str | None = None,
    registry: ToolRegistry | None = None,
    sandbox_provider: SandboxProvider | None = None,
    memory: MemoryManager | None = None,
    approvals: ApprovalManager | None = None,
    subagents: SubagentExecutor | None = None,
    budget: ContextBudget | None = None,
    config: AgentConfig | None = None,
    checkpointer: InMemoryCheckpointer | None = None,
    middlewares: list[Middleware] | None = None,
) -> LeadAgent:
    """对应 make_lead_agent 的离线装配入口；返回的 LeadAgent 可直接 run/resume。"""
    agent_config = config or AgentConfig()
    return LeadAgent(
        config=agent_config,
        model=model,
        registry=registry,
        sandbox_provider=sandbox_provider or LocalVirtualSandboxProvider(seed=seed_default_skills),
        compactor=ContextCompactor(budget or ContextBudget()),
        approvals=approvals,
        subagents=subagents,
        memory=memory,
        middlewares=middlewares,
        checkpointer=checkpointer or InMemoryCheckpointer(),
    )