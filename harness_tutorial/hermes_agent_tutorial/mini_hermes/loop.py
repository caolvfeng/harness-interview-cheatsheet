"""mini_hermes.loop —— AIAgent 门面与单轮生命周期（9 步）。

真实源码：run_agent.py（class AIAgent: chat / run_conversation 门面）、
agent/conversation_loop.py（_restore_or_build_system_prompt、_maybe_inject_run_budget_wrapup 等）、
agent/turn_*.py（step / api_call / api_error / tool_round / context_compaction / finalizer）、
agent/iteration_budget.py。讲义第 6、7 章逐段讲。
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import message as M
from .callbacks import CallbackBus
from .compaction import CompactionResult, ContextCompressor
from .config import HermesConfig, HermesHome
from .gateway import GatewayRunner  # noqa: F401  (仅供类型/文档引用)
from .memory import MemoryManager, MemoryStore, memory_tool
from .persona import load_soul
from .prompt import CachePlan, FrozenPrompt, VolatileLayer
from .provider import FallbackChain, LLMError, LLMResponse, ScriptedModel
from .registry import AGENT_LOOP_TOOLS, ToolRegistry, ToolResult
from .approval import ApprovalPolicy, ToolPipeline
from .session import SessionSearch, SessionStore
from .skills import SkillRegistry
from .subagent import delegate_task, delegate_tasks

DEFAULT_IDENTITY = "You are Hermes, a general-purpose agent with a persistent memory and reusable skills."
DEFAULT_DATE_LINE = "2026-01-01 (demo clock)"


class IterationBudget:
    """线程安全 consume/refund 计数；父子各自一份，相加可超过父上限（真实 iteration_budget.py）。"""

    def __init__(self, max_total: int):
        self.max_total = max_total
        self._used = 0
        self._lock = threading.Lock()

    def consume(self) -> bool:
        with self._lock:
            if self._used >= self.max_total:
                return False
            self._used += 1
            return True

    def refund(self) -> None:
        with self._lock:
            if self._used > 0:
                self._used -= 1

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    @property
    def remaining(self) -> int:
        with self._lock:
            return max(0, self.max_total - self._used)


@dataclass
class AgentResult:
    final_text: str
    session_id: str
    iterations: int
    compressed: bool = False
    interrupted: bool = False
    budget_exhausted: bool = False
    fallback_used: bool = False
    events: list[dict[str, Any]] = field(default_factory=list)
    messages: list[dict[str, Any]] = field(default_factory=list)


class AIAgent:
    """一个可会话、可中断、可压缩、可学习闭环的 agent 实例。"""

    def __init__(
        self,
        model: Any = None,
        *,
        home: HermesHome | str | Path | None = None,
        config: HermesConfig | None = None,
        session_store: SessionStore | None = None,
        session_id: str | None = None,
        title: str = "",
        platform: str = "cli",
        memory_store: MemoryStore | None = None,
        skills: SkillRegistry | None = None,
        registry: ToolRegistry | None = None,
        pipeline: ToolPipeline | None = None,
        callbacks: CallbackBus | None = None,
        compressor: ContextCompressor | None = None,
        cwd: str | Path | None = None,
        system_parts: dict[str, str] | None = None,
        child_model_factory: Any = None,
        depth: int = 0,
        max_turns: int | None = None,
        persist: bool = True,
    ):
        self.config = config or HermesConfig()
        self.home = home if isinstance(home, HermesHome) else HermesHome(home or Path.cwd() / ".hermes_home", self.config.profile)
        self.home.ensure()
        self.model = model
        self.child_model_factory = child_model_factory
        self.persist = persist

        self.session_store = session_store or SessionStore(self.home.sessions_db)
        self.session_id = session_id or self.session_store.create_session(title=title, platform=platform)
        self.store_lock = threading.Lock()

        self.memory = memory_store or MemoryStore(self.home, memory_char_limit=self.config.memory_char_limit,
                                                  user_char_limit=self.config.user_char_limit)
        self.memory_manager = MemoryManager(self.memory)
        self.skills = skills or SkillRegistry(self.home.skills_dir).scan()
        self.registry = registry or ToolRegistry()
        self.callbacks = callbacks or CallbackBus()
        self.pipeline = pipeline or ToolPipeline(self.registry, on_event=lambda k, p: self.callbacks.emit(f"tool_{'progress' if k == 'post_tool_call' else 'progress'}", p))

        self.compressor = compressor or ContextCompressor(
            context_window=self.config.context_window,
            preflight_ratio=self.config.preflight_compact_ratio,
            hygiene_ratio=self.config.hygiene_compact_ratio,
            keep_last=self.config.keep_last_messages,
        )
        self.iteration_budget = IterationBudget(max_turns or self.config.max_turns)
        self.session_search = SessionSearch(self.session_store)
        self.cwd = Path(cwd) if cwd else Path.cwd()
        self.system_parts = dict(system_parts or {})

        self.messages: list[dict[str, Any]] = []
        self.frozen: FrozenPrompt | None = None
        self.events: list[dict[str, Any]] = []
        self.final_text = ""
        self.budget_exhausted = False
        self.live_interrupted = False
        self.depth = depth
        self.can_delegate = depth == 0
        self.todos: list[dict[str, Any]] = []

        self._interrupt_event = threading.Event()
        self._cache_plan = CachePlan()
        self.total_usage = {"prompt_tokens": 0, "completion_tokens": 0}
        self.compressions: list[CompactionResult] = []

        if session_id and persist:
            history = self.session_store.load(session_id)
            if history:
                self.messages = history

    # ── 事件记录 ─────────────────────────────────────────────────────────
    def _event(self, kind: str, **data: Any) -> None:
        self.events.append({"i": len(self.events), "type": kind, **data})

    # ── 中断 ─────────────────────────────────────────────────────────────
    def interrupt(self) -> None:
        self._interrupt_event.set()

    # ── 持久化 ───────────────────────────────────────────────────────────
    def _persist(self, msg: dict[str, Any]) -> None:
        if self.persist:
            self.session_store.append(self.session_id, msg)

    # ── Prompt 冻结 ──────────────────────────────────────────────────────
    def _ensure_frozen(self) -> FrozenPrompt:
        if self.frozen is None:
            from .persona import load_context_files
            tiers = FrozenPrompt.from_sources(
                identity=self.system_parts.get("identity", DEFAULT_IDENTITY),
                soul=self.system_parts.get("soul", load_soul(self.home)),
                tool_guidance=self.system_parts.get("tool_guidance", "Use tools when they help; answer directly otherwise."),
                skills_index=self.skills.index_block(),
                context_files=load_context_files(self.cwd),
                memory_store=self.memory,
                date_line=self.system_parts.get("date_line", DEFAULT_DATE_LINE),
            )
            self.frozen = tiers
            self._event("prompt_frozen", chars=len(tiers.text), tiers={k: len(v) for k, v in tiers.tiers.section_names().items()})
        return self.frozen

    # ── 一次（可中断的）API 调用 ─────────────────────────────────────────
    def _raw_complete(self, api_messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        if isinstance(self.model, FallbackChain):
            before = len(self.model.attempts)
            try:
                resp = self.model.complete(api_messages, tools)
            finally:
                new_attempts = self.model.attempts[before:]
                bad = [a for a in new_attempts if a["outcome"] != "ok"]
                self._event("api_call", mode=self.model.providers[0].api_mode, attempts=len(new_attempts), fallback=bool(bad))
                if bad:
                    self._event("fallback", attempts=new_attempts, final=self.model.final_provider)
            return resp
        if isinstance(self.model, ScriptedModel):
            resp = self.model.complete({"messages": api_messages, "tools": tools, "api_mode": self.model.api_mode})
            self._event("api_call", mode=self.model.api_mode, provider=resp.provider)
            return resp
        raise TypeError("model 必须是 ScriptedModel 或 FallbackChain")

    def _interruptible_api_call(self, api_messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse | None:
        """后台线程发请求，主线程监听中断；中断后丢弃本次响应，不污染历史。"""
        box: dict[str, Any] = {}

        def worker() -> None:
            try:
                box["resp"] = self._raw_complete(api_messages, tools)
            except Exception as exc:  # noqa: BLE001 - 交回主线程分类
                box["err"] = exc

        t = threading.Thread(target=worker, name="hermes-api-call", daemon=True)
        t.start()
        while t.is_alive():
            if self._interrupt_event.is_set():
                return None
            t.join(0.005)
        if self._interrupt_event.is_set():
            return None
        if "err" in box:
            raise box["err"]
        return box["resp"]

    # ── 工具执行 ─────────────────────────────────────────────────────────
    def _run_agent_loop_tool(self, name: str, args: dict[str, Any]) -> str:
        if name == "memory":
            return memory_tool(self.memory, action=args.get("action"), target=args.get("target", "memory"),
                               content=args.get("content"), old_text=args.get("old_text"), new_text=args.get("new_text"))
        if name == "session_search":
            return self.session_search.tool_text(args.get("query", ""), limit=int(args.get("limit", 5)), exclude_session=self.session_id)
        if name == "todo_list":
            if "items" in args:
                self.todos = [{"item": x, "done": False} for x in args["items"]]
            elif args.get("done") is not None:
                idx = int(args["done"])
                if 0 <= idx < len(self.todos):
                    self.todos[idx]["done"] = True
            return json.dumps({"todos": self.todos}, ensure_ascii=False)
        if name == "delegate_task":
            if not self.can_delegate:
                return json.dumps({"error": "子代理不能再委派（depth=%d）" % self.depth}, ensure_ascii=False)
            tasks = args.get("tasks") or ([args["task"]] if args.get("task") else [])
            results = delegate_tasks(self, tasks, max_iterations=args.get("max_iterations"), parallel=len(tasks) > 1)
            for r in results:
                self._event("delegated", task_id=r.task_id, status=r.status, iterations=r.iterations, child_msgs=r.child_history_len)
            return json.dumps({"results": [{"task_id": r.task_id, "status": r.status, "output": r.output,
                                            "iterations": r.iterations, "budget": r.budget} for r in results]}, ensure_ascii=False)
        raise KeyError(name)

    def _exec_one_tool(self, tc: dict[str, Any]) -> tuple[str, str, str]:
        call_id = tc["id"]
        name = tc["function"]["name"]
        try:
            args = json.loads(tc["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            args = {}
        self.callbacks.emit("tool_generated", {"name": name, "id": call_id}, advance_ms=1)
        if name in AGENT_LOOP_TOOLS:
            try:
                text = self._run_agent_loop_tool(name, args)
                ok = True
            except Exception as exc:  # noqa: BLE001
                text, ok = f"Error: {type(exc).__name__}: {exc}", False
        else:
            res = self.pipeline.call(name, args)
            text, ok = res.as_text(), res.ok
        return call_id, name, text

    def _run_tools(self, tool_calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """单个工具主线程执行；多个工具并发但按原调用顺序回填；clarify 等交互工具强制串行。"""
        names = [tc["function"]["name"] for tc in tool_calls]
        interactive = {"clarify", "ask_user"}
        if len(tool_calls) > 1 and not (interactive & set(names)):
            with ThreadPoolExecutor(max_workers=min(4, len(tool_calls))) as pool:
                futures = [pool.submit(self._exec_one_tool, tc) for tc in tool_calls]
                ordered = [f.result() for f in futures]   # future 列表顺序 = 原调用顺序
        else:
            ordered = [self._exec_one_tool(tc) for tc in tool_calls]
        out: list[dict[str, Any]] = []
        for i, (call_id, name, text) in enumerate(ordered):
            self._event("tool_result", index=i, name=name, chars=len(text), ok=not text.startswith("Error: "))
            out.append(M.tool_result(call_id, name, text))
        return out

    # ── 请求装配 ─────────────────────────────────────────────────────────
    def _build_request(self, notices: list[str]) -> list[dict[str, Any]]:
        frozen = self._ensure_frozen()
        sys_msg = M.system(frozen.text)
        api_messages = [sys_msg] + [dict(m) for m in self.messages]
        if notices:
            api_messages = VolatileLayer(notices).applied(api_messages)
        # 缓存断点：Anthropic 模式把 system 拆成带 cache_control 的 blocks；最后一条消息打移动断点
        mode = getattr(self.model, "api_mode", None) or getattr(getattr(self.model, "providers", [None])[0], "api_mode", "chat_completions")
        if isinstance(self.model, FallbackChain) and self.model.providers:
            mode = self.model.providers[self.model.active_index].api_mode
        if mode == "anthropic_messages":
            api_messages[0] = {"role": "system", "content": self._cache_plan.mark_system(frozen.tiers)}
            api_messages = self._cache_plan.mark_messages(api_messages)
        return api_messages

    # ── 单轮生命周期 ─────────────────────────────────────────────────────
    def run_conversation(self, user_text: str) -> AgentResult:
        start_events = len(self.events)
        self._interrupt_event.clear()
        self.budget_exhausted = False
        self.interrupted = False

        # 1) 追加用户消息并持久化
        user_msg = M.user(user_text)
        self.messages.append(user_msg)
        self._persist(user_msg)

        # 2) 复用会话内冻结 prompt（首次构建）
        frozen = self._ensure_frozen()
        self._event("prompt_reused" if frozen.build_count == 1 and len(self.events) > 1 else "prompt_ready", chars=len(frozen.text))

        # 外部记忆召回：只在请求的 volatile 层注入，不落库
        recall = self.memory_manager.prefetch_all(user_text, session_id=self.session_id)

        # 3) 预检压缩（50%）
        if self.compressor.should_compress_preflight(self.messages):
            res = self.compressor.compress(
                self.messages, reason="preflight", session_id=self.session_id, session_store=self.session_store,
                on_pre_compress=lambda msgs: self.memory_manager.on_pre_compress(msgs),
            )
            self._apply_compaction(res)

        # 4~8) 迭代循环：装请求 → 临时层 → 缓存标记 → 可中断调用 → 工具回环
        tools = self.registry.schemas(self.registry.available())
        final = ""
        while True:
            if not self.iteration_budget.consume():
                self.budget_exhausted = True
                self._event("budget_exhausted", used=self.iteration_budget.used, max=self.iteration_budget.max_total)
                final = "（迭代预算已耗尽：本轮在给出最终答复前被停止，已完成的工具结果均已保留）"
                self.messages.append(M.assistant(final))
                self._persist(self.messages[-1])
                break

            step_no = self.iteration_budget.used
            self._event("step", n=step_no, msgs=len(self.messages))
            self.callbacks.emit("step", {"n": step_no}, advance_ms=1)

            notices: list[str] = []
            remaining = self.iteration_budget.remaining
            if remaining <= max(2, int(self.iteration_budget.max_total * 0.1)):
                notices.append(f"iteration budget low: {remaining} left")
            pressure = self.compressor.pressure(self.messages)
            if pressure >= 0.40:
                notices.append(f"context pressure {pressure:.0%}")
            if recall:
                notices.append(recall)

            api_messages = self._build_request(notices)
            self._event("request", api_mode=getattr(self.model, "api_mode", None) or "chain", msgs=len(api_messages),
                        notices=len(notices), cache_breakpoints=(3 if notices or True else 0) if "anthropic" in str(getattr(self.model, "api_mode", "")) else 0)

            # 7) 可中断 API 调用
            self.callbacks.emit("thinking", {"step": step_no}, advance_ms=1)
            try:
                resp = self._interruptible_api_call(api_messages, tools)
            except LLMError as exc:
                self._event("api_error", error=str(exc))
                final = f"（模型调用失败：{exc}）"
                self.messages.append(M.assistant(final))
                self._persist(self.messages[-1])
                break

            if resp is None:  # 被中断：丢弃本次响应，不写历史
                self.interrupted = True
                self._event("interrupted", step=step_no)
                self.callbacks.emit("status", {"event": "interrupted"}, advance_ms=1)
                final = "（本轮已被用户中断，部分响应已丢弃，历史未被污染）"
                break

            self.total_usage["prompt_tokens"] += resp.usage.get("prompt_tokens", 0)
            self.total_usage["completion_tokens"] += resp.usage.get("completion_tokens", 0)
            if resp.reasoning:
                self.callbacks.emit("reasoning", {"chars": len(resp.reasoning)}, advance_ms=1)

            if resp.tool_calls:
                # 8) 有工具调用：回填 assistant(tool_calls) → 执行 → 按序回填 tool 结果 → 回到循环
                a_msg = resp.as_assistant_message()
                self.messages.append(a_msg)
                self._persist(a_msg)
                self._event("tool_calls", n=len(resp.tool_calls), names=[tc["function"]["name"] for tc in resp.tool_calls])
                tool_msgs = self._run_tools(resp.tool_calls)
                for tm in tool_msgs:
                    self.messages.append(tm)
                    self._persist(tm)
                continue

            # 9) 纯文本答复：持久化后返回
            final = resp.content
            a_msg = M.assistant(final, reasoning=resp.reasoning or None)
            self.messages.append(a_msg)
            self._persist(a_msg)
            self.callbacks.emit("stream_delta", {"chars": len(final)}, advance_ms=1)
            self._event("final", chars=len(final))
            break

        self.final_text = final
        # 轮末：同步外部记忆提供者（真实工程还有后台复盘 fork，本 mini 版不自动发起）
        self.memory_manager.sync_all(user_text, final, session_id=self.session_id)
        return AgentResult(
            final_text=final, session_id=self.session_id, iterations=self.iteration_budget.used,
            compressed=any(self.events[i].get("type") == "compact" for i in range(start_events, len(self.events))),
            interrupted=self.interrupted, budget_exhausted=self.budget_exhausted,
            fallback_used=any(self.events[i].get("type") == "fallback" for i in range(start_events, len(self.events))),
            events=self.events[start_events:], messages=list(self.messages),
        )

    def chat(self, message: str) -> str:
        return self.run_conversation(message).final_text

    # ── 压缩应用 ─────────────────────────────────────────────────────────
    def _apply_compaction(self, res: CompactionResult) -> None:
        if not res.happened:
            return
        dropped = res.dropped
        old_session = self.session_id
        self.messages = list(res.messages)
        if res.child_session_id:
            self.session_id = res.child_session_id
        if self.frozen is not None:
            self.frozen.rebuild_after_compaction(self.memory)
        self.compressions.append(res)
        self._event("compact", reason=res.reason, dropped=dropped, kept=res.kept, strategy=res.strategy,
                    child_session=res.child_session_id, parent_session=old_session, memory_flushed=res.memory_flushed)

    def compress_now(self, reason: str = "hygiene") -> str:
        """Gateway `/compress` 命令 / 轮间卫生压缩的入口。"""
        msgs = self.messages
        if reason == "hygiene" and not self.compressor.should_compress_hygiene(msgs):
            return f"未达卫生压缩阈值（{self.compressor.pressure(msgs):.0%} < {self.config.hygiene_compact_ratio:.0%}）"
        res = self.compressor.compress(msgs, reason=reason, session_id=self.session_id, session_store=self.session_store,
                                       on_pre_compress=lambda m: self.memory_manager.on_pre_compress(m))
        self._apply_compaction(res)
        return f"已压缩：丢弃 {res.dropped} 条、保留 {res.kept} 条，子会话 {res.child_session_id}"

    # ── 子代理 ───────────────────────────────────────────────────────────
    def spawn_child(self, task: str, *, max_iterations: int | None = None, label: str = "") -> "AIAgent":
        """隔离子代理：全新 messages、新 session、独立 IterationBudget；共享记忆与技能（只读视角）。"""
        model = self.child_model_factory() if self.child_model_factory else self.model
        child = AIAgent(
            model, home=self.home, config=self.config, session_store=self.session_store,
            session_id=None, title=f"subagent:{label or 'task'}", platform="subagent",
            memory_store=self.memory, skills=self.skills, registry=self.registry, callbacks=CallbackBus(),
            cwd=self.cwd, depth=self.depth + 1,
            max_turns=max_iterations or self.config.delegation_max_iterations,
            child_model_factory=self.child_model_factory,
        )
        child.pipeline = self.pipeline
        return child

    # ── 便捷构造：从网关等入口按会话键获取/恢复 ───────────────────────────
    def resume(self, session_id: str) -> "AIAgent":
        self.session_id = session_id
        self.messages = self.session_store.load(session_id)
        return self