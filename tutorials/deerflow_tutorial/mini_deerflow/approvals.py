"""HITL 审批：策略、请求存储与决策状态机。

对应真实 DeerFlow 的 approvals/{policy,store,runtime,middleware}.py 与 gateway/hitl_approval.py。
离线版把审批嵌进工具调用前：pending -> (approved | denied | expired)，恢复 run 时按决策重跑工具节点。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any


class ApprovalStatus:
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


@dataclass
class ApprovalRequest:
    request_id: str
    run_id: str
    thread_id: str
    tool_call_id: str
    tool_name: str
    args: dict[str, Any]
    status: str = ApprovalStatus.PENDING
    decided_by: str | None = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "run_id": self.run_id,
            "thread_id": self.thread_id,
            "tool_call_id": self.tool_call_id,
            "tool_name": self.tool_name,
            "args": copy.deepcopy(self.args),
            "status": self.status,
            "decided_by": self.decided_by,
            "reason": self.reason,
        }


class ApprovalStore:
    def __init__(self) -> None:
        self.requests: dict[str, ApprovalRequest] = {}
        self._seq = 0
        self.audit: list[dict[str, Any]] = []

    def create(self, run_id: str, thread_id: str, tool_call_id: str, tool_name: str, args: dict[str, Any]) -> ApprovalRequest:
        self._seq += 1
        request_id = f"apr-{self._seq:04d}"
        request = ApprovalRequest(
            request_id=request_id,
            run_id=run_id,
            thread_id=thread_id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            args=copy.deepcopy(args),
        )
        self.requests[request_id] = request
        self.audit.append({"request_id": request_id, "event": "created", "tool": tool_name})
        return request

    def get(self, request_id: str) -> ApprovalRequest:
        if request_id not in self.requests:
            raise KeyError(f"审批请求不存在：{request_id}")
        return self.requests[request_id]

    def pending_for_run(self, run_id: str) -> list[ApprovalRequest]:
        return [r for r in self.requests.values() if r.run_id == run_id and r.status == ApprovalStatus.PENDING]

    def decide(self, request_id: str, decision: str, *, decided_by: str = "user", reason: str = "") -> ApprovalRequest:
        if decision not in (ApprovalStatus.APPROVED, ApprovalStatus.DENIED):
            raise ValueError(f"非法审批决定：{decision}")
        request = self.get(request_id)
        if request.status != ApprovalStatus.PENDING:
            raise ValueError(f"审批请求已是终态：{request.status}")
        request.status = decision
        request.decided_by = decided_by
        request.reason = reason
        self.audit.append({"request_id": request_id, "event": decision, "by": decided_by})
        return request

    def expire(self, request_id: str) -> ApprovalRequest:
        request = self.get(request_id)
        if request.status == ApprovalStatus.PENDING:
            request.status = ApprovalStatus.EXPIRED
            self.audit.append({"request_id": request_id, "event": "expired"})
        return request

    def stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for req in self.requests.values():
            counts[req.status] = counts.get(req.status, 0) + 1
        return {
            "total": len(self.requests),
            "counts": dict(sorted(counts.items())),
            "requests": [r.to_dict() for r in self.requests.values()],
            "audit": copy.deepcopy(self.audit),
        }


@dataclass
class ApprovalPolicy:
    always_require: set[str] = field(default_factory=set)
    require_shell_rm: bool = True
    max_pending: int = 8

    def requires(self, tool_name: str, args: dict[str, Any], *, tool_flag: bool = False) -> bool:
        if tool_flag or tool_name in self.always_require:
            return True
        if self.require_shell_rm and tool_name == "bash":
            command = str(args.get("command", ""))
            if "rm " in f" {command} " or "rm -" in command:
                return True
        return False


class ApprovalManager:
    def __init__(self, store: ApprovalStore | None = None, policy: ApprovalPolicy | None = None) -> None:
        self.store = store or ApprovalStore()
        self.policy = policy or ApprovalPolicy()

    def check(
        self,
        *,
        run_id: str,
        thread_id: str,
        tool_call_id: str,
        tool_name: str,
        args: dict[str, Any],
        tool_flag: bool = False,
    ) -> tuple[str, ApprovalRequest | None]:
        """返回 (status, request)。status=not_required 表示无需审批。"""
        if not self.policy.requires(tool_name, args, tool_flag=tool_flag):
            return "not_required", None
        for req in self.store.requests.values():
            if req.run_id == run_id and req.tool_call_id == tool_call_id:
                return req.status, req
        if len(self.store.pending_for_run(run_id)) >= self.policy.max_pending:
            raise RuntimeError("待审批请求过多")
        req = self.store.create(run_id, thread_id, tool_call_id, tool_name, args)
        return req.status, req

    def decision_for(self, run_id: str, tool_call_id: str) -> str | None:
        for req in self.store.requests.values():
            if req.run_id == run_id and req.tool_call_id == tool_call_id:
                return req.status
        return None