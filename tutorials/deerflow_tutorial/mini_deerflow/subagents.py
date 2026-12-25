"""子代理：委派、预算、取消、超时与结果契约。

真实 DeerFlow 的 subagents/ 由 SubagentExecutor（server-side execution_id）驱动后台委派，
并通过 tool_call_id 关联父 run 的 ToolMessage / SSE / 持久化。
离线实现同步执行，但保留同样的状态机与预算边界：
queued -> running -> completed | failed | cancelled | budget_exhausted | timeout
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from .messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from .models import ModelError
from .tools import ToolResult


@dataclass
class SubagentSpec:
    name: str
    description: str
    system_prompt: str
    allowed_tools: list[str] = field(default_factory=list)
    max_turns: int = 4
    timeout_s: float = 10.0
    turn_latency_s: float = 1.0

    def public_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "allowed_tools": list(self.allowed_tools),
            "max_turns": self.max_turns,
            "timeout_s": self.timeout_s,
        }


@dataclass
class SubagentBudget:
    max_concurrent: int = 2
    max_total: int = 4
    default_max_turns: int = 4
    default_timeout_s: float = 10.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_concurrent": self.max_concurrent,
            "max_total": self.max_total,
            "default_max_turns": self.default_max_turns,
            "default_timeout_s": self.default_timeout_s,
        }


@dataclass
class CancelToken:
    cancelled: bool = False
    cancel_on_turn: int | None = None
    reason: str = ""

    def should_cancel(self, turn: int) -> bool:
        if self.cancel_on_turn is not None and turn >= self.cancel_on_turn:
            self.cancelled = True
            self.reason = self.reason or f"cancelled_before_turn_{turn}"
        return self.cancelled


@dataclass
class SubagentResult:
    execution_id: str
    spec_name: str
    task: str
    status: str = "queued"
    output: str = ""
    turns: int = 0
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    error: dict[str, Any] | None = None
    elapsed_s: float = 0.0
    tool_call_id: str | None = None
    events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "spec_name": self.spec_name,
            "task": self.task,
            "status": self.status,
            "output": self.output,
            "turns": self.turns,
            "tool_calls": copy.deepcopy(self.tool_calls),
            "usage": dict(self.usage),
            "error": copy.deepcopy(self.error),
            "elapsed_s": round(self.elapsed_s, 3),
            "tool_call_id": self.tool_call_id,
            "events": copy.deepcopy(self.events),
        }


@dataclass
class ContractReport:
    ok: bool
    violations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "violations": list(self.violations)}


class SubagentExecutor:
    def __init__(self, budget: SubagentBudget | None = None) -> None:
        self.budget = budget or SubagentBudget()
        self.results: dict[str, SubagentResult] = {}
        self.correlations: dict[str, str] = {}
        self.active: set[str] = set()
        self.total_started = 0
        self._seq = 0
        self.log: list[dict[str, Any]] = []

    def delegate(
        self,
        spec: SubagentSpec,
        task: str,
        *,
        model: Any,
        registry: Any,
        ctx: Any = None,
        parent_run_id: str = "run-1",
        tool_call_id: str | None = None,
        cancel_token: CancelToken | None = None,
        max_turns: int | None = None,
        timeout_s: float | None = None,
    ) -> SubagentResult:
        self._seq += 1
        execution_id = f"sa-{self._seq:04d}"
        result = SubagentResult(
            execution_id=execution_id,
            spec_name=spec.name,
            task=task,
            tool_call_id=tool_call_id,
        )
        self.results[execution_id] = result
        if tool_call_id:
            self.correlations[tool_call_id] = execution_id
        result.events.append({"type": "subagent.created", "execution_id": execution_id, "parent_run_id": parent_run_id})

        if self.total_started >= self.budget.max_total:
            result.status = "rejected"
            result.error = {"code": "max_total_exceeded", "message": f"超过单 run 子代理总数 {self.budget.max_total}"}
            result.events.append({"type": "subagent.rejected", "reason": result.error["code"]})
            self.log.append({"execution_id": execution_id, "status": result.status})
            return result
        if len(self.active) >= self.budget.max_concurrent:
            result.status = "rejected"
            result.error = {"code": "max_concurrent_exceeded", "message": f"超过并发上限 {self.budget.max_concurrent}"}
            result.events.append({"type": "subagent.rejected", "reason": result.error["code"]})
            self.log.append({"execution_id": execution_id, "status": result.status})
            return result

        self.total_started += 1
        self.active.add(execution_id)
        result.status = "running"
        result.events.append({"type": "subagent.started", "spec": spec.name})
        self.log.append({"execution_id": execution_id, "status": "running"})

        turns_limit = min(spec.max_turns, max_turns) if max_turns is not None else spec.max_turns
        turns_limit = min(turns_limit, self.budget.default_max_turns) if max_turns is None else turns_limit
        effective_timeout = timeout_s if timeout_s is not None else min(spec.timeout_s, self.budget.default_timeout_s)
        token = cancel_token or CancelToken()

        messages: list[BaseMessage] = [
            SystemMessage(content=spec.system_prompt),
            HumanMessage(content=task),
        ]
        allowed = set(spec.allowed_tools)
        try:
            while result.turns < turns_limit:
                if token.should_cancel(result.turns + 1):
                    result.status = "cancelled"
                    result.error = {"code": "cancelled", "message": token.reason}
                    result.events.append({"type": "subagent.cancelled", "turn": result.turns + 1})
                    break
                if (result.turns + 1) * spec.turn_latency_s > effective_timeout:
                    result.status = "timeout"
                    result.error = {"code": "timeout", "message": f"超过 timeout={effective_timeout}s"}
                    result.events.append({"type": "subagent.timeout", "turn": result.turns + 1})
                    break
                result.turns += 1
                result.elapsed_s += spec.turn_latency_s
                reply = model.call(messages, [])
                usage = getattr(reply, "usage", {}) or {}
                result.usage["input_tokens"] = result.usage.get("input_tokens", 0) + int(usage.get("input_tokens", 0))
                result.usage["output_tokens"] = result.usage.get("output_tokens", 0) + int(usage.get("output_tokens", 0))
                messages.append(reply)
                if not reply.tool_calls:
                    result.output = reply.content
                    result.status = "completed"
                    result.events.append({"type": "subagent.completed", "turns": result.turns})
                    break
                for call in reply.tool_calls:
                    call_record = {"id": call.id, "name": call.name, "args": dict(call.args)}
                    result.tool_calls.append(call_record)
                    if call.name not in allowed:
                        tool_result = ToolResult.fail(
                            {
                                "code": "tool_not_allowed",
                                "message": f"子代理 {spec.name} 不允许使用工具 {call.name}",
                                "retryable": False,
                            }
                        )
                    else:
                        tool_result = registry.invoke(call.name, call.args, ctx, call_id=f"{execution_id}:{call.id}")
                    event = {
                        "type": "subagent.tool_result",
                        "tool": call.name,
                        "ok": tool_result.ok,
                        "call_id": call.id,
                    }
                    if not tool_result.ok and getattr(tool_result, "error", None):
                        event["code"] = tool_result.error.get("code")
                        event["retryable"] = tool_result.error.get("retryable")
                    result.events.append(event)
                    messages.append(
                        ToolMessage(
                            content=tool_result.content if tool_result.ok else f"ERROR {tool_result.error}",
                            tool_call_id=call.id,
                            name=call.name,
                            is_error=not tool_result.ok,
                        )
                    )
            else:
                result.status = "budget_exhausted"
                result.error = {"code": "max_turns_exhausted", "message": f"达到 max_turns={turns_limit}"}
                result.events.append({"type": "subagent.budget_exhausted", "turns": result.turns})
        except ModelError as exc:
            result.status = "failed"
            result.error = exc.to_dict()
            result.events.append({"type": "subagent.failed", "code": exc.code})
        except Exception as exc:  # 子代理失败不能击穿父 run
            result.status = "failed"
            result.error = {"code": "executor_error", "message": f"{type(exc).__name__}: {exc}"}
            result.events.append({"type": "subagent.failed", "code": "executor_error"})
        finally:
            self.active.discard(execution_id)
            result.events.append({"type": "subagent.finished", "status": result.status})
            self.log.append({"execution_id": execution_id, "status": result.status, "turns": result.turns})
        return result

    def cancel(self, execution_id: str) -> bool:
        """在异步实现里设置取消位；同步演示中用 CancelToken 在 turn 间检查。"""
        result = self.results.get(execution_id)
        if result is None or result.status != "running":
            return False
        result.events.append({"type": "subagent.cancel_requested"})
        return True

    def stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for r in self.results.values():
            counts[r.status] = counts.get(r.status, 0) + 1
        return {
            "budget": self.budget.to_dict(),
            "total_started": self.total_started,
            "active": sorted(self.active),
            "counts": dict(sorted(counts.items())),
            "correlations": dict(sorted(self.correlations.items())),
        }


def check_contract(
    result: SubagentResult,
    *,
    required_sections: tuple[str, ...] = (),
    min_chars: int = 0,
    max_turns: int | None = None,
) -> ContractReport:
    """验收子代理交付契约：状态、非空输出、结构段与预算。"""
    violations: list[str] = []
    if result.status != "completed":
        violations.append(f"status={result.status}，只有 completed 才能进入父上下文")
    if not result.output.strip():
        violations.append("output 为空")
    if min_chars and len(result.output.strip()) < min_chars:
        violations.append(f"output 长度 {len(result.output.strip())} < {min_chars}")
    for section in required_sections:
        if section not in result.output:
            violations.append(f"缺少必需段落：{section}")
    if max_turns is not None and result.turns > max_turns:
        violations.append(f"turns={result.turns} 超过预算 {max_turns}")
    if result.status == "completed" and result.error is not None:
        violations.append("completed 状态不应携带 error")
    return ContractReport(ok=not violations, violations=violations)