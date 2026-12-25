"""mini_hermes.approval —— 危险命令审批、pre/post 工具 hook 与工具执行管线。

真实源码：tools/approval.py、tools/approval_yolo.py、tools/approval_wrappers.py、
tools/calls.py（_pre_dispatch_guards / _emit_on_tool_start_hook / _emit_post_tool_call_hook）、
gateway/hooks.py。讲义第 21、25 章逐段讲。
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .registry import ToolRegistry, ToolResult


@dataclass(frozen=True)
class DangerRule:
    code: str
    pattern: re.Pattern[str]
    reason: str


DANGER_RULES: tuple[DangerRule, ...] = (
    DangerRule("rm_root", re.compile(r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f?|-[a-zA-Z]*f[a-zA-Z]*r?)\s+/(\s|$|\*)"), "递归删除根目录"),
    DangerRule("rm_wildcard", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(\*|~|\.\.|/home|/etc|/usr)"), "递归删除通配/系统目录"),
    DangerRule("sudo", re.compile(r"(^|[;&|]\s*)sudo\b"), "提权执行"),
    DangerRule("curl_pipe_sh", re.compile(r"\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b"), "下载内容直接交给 shell 执行"),
    DangerRule("chmod_777", re.compile(r"\bchmod\s+(-R\s+)?0?777\b"), "放开全部权限"),
    DangerRule("mkfs", re.compile(r"\bmkfs(\.\w+)?\b|\bdd\s+if=.*of=/dev/"), "格式化/直写块设备"),
    DangerRule("power", re.compile(r"\b(shutdown|reboot|halt|poweroff)\b"), "关机/重启"),
    DangerRule("write_system", re.compile(r">\s*/etc/|tee\s+/etc/"), "写入系统配置"),
)


def classify_command(command: str) -> list[DangerRule]:
    return [rule for rule in DANGER_RULES if rule.pattern.search(command or "")]


@dataclass
class Decision:
    allowed: bool
    status: str                 # no_rule | approved | denied | yolo_bypass | unattended_blocked
    reason: str = ""
    rules: list[str] = field(default_factory=list)
    decided_by: str = ""        # approver | yolo | policy | nobody

    def one_line(self) -> str:
        return f"{self.status}({self.decided_by or '-'}){':' + ','.join(self.rules) if self.rules else ''} {self.reason}".strip()


class ApprovalPolicy:
    """有规则才问；无人可问时默认拒绝（fail-closed）；--yolo 跳过询问但留下审计记录。"""

    def __init__(self, *, interactive: bool = True, yolo: bool = False,
                 approver: Callable[[str, list[str]], bool] | None = None):
        self.interactive = interactive
        self.yolo = yolo
        self.approver = approver
        self.audit: list[dict[str, Any]] = []

    def check(self, command: str) -> Decision:
        rules = [r.code for r in classify_command(command)]
        if not rules:
            d = Decision(True, "no_rule", decided_by="policy")
        elif self.yolo:
            d = Decision(True, "yolo_bypass", reason="--yolo 跳过审批（审计仍记录）", rules=rules, decided_by="yolo")
        elif not self.interactive:
            d = Decision(False, "unattended_blocked", reason="无人值守路径没有人可以回答审批 → 默认拒绝", rules=rules, decided_by="nobody")
        elif self.approver is None:
            d = Decision(False, "denied", reason="没有配置审批回调 → 默认拒绝", rules=rules, decided_by="nobody")
        else:
            ok = bool(self.approver(command, rules))
            d = Decision(ok, "approved" if ok else "denied", reason="审批人放行" if ok else "审批人拒绝",
                         rules=rules, decided_by="approver")
        self.audit.append({"command": command, "status": d.status, "rules": d.rules})
        return d


class HookBus:
    """插件 hook：pre_tool_call 可改写参数或拒绝；post_tool_call 只观察。"""

    def __init__(self) -> None:
        self.pre: list[tuple[str, Callable[[dict[str, Any]], Any]]] = []
        self.post: list[tuple[str, Callable[[dict[str, Any]], Any]]] = []
        self.trace: list[dict[str, Any]] = []

    def on_pre(self, plugin: str, fn: Callable[[dict[str, Any]], Any]) -> None:
        self.pre.append((plugin, fn))

    def on_post(self, plugin: str, fn: Callable[[dict[str, Any]], Any]) -> None:
        self.post.append((plugin, fn))


class ToolPipeline:
    """一次工具调用的完整管线：pre hooks → 审批 → registry 分发 → post hooks。"""

    APPROVAL_TOOLS = {"terminal", "shell", "execute_code"}

    def __init__(self, registry: ToolRegistry, *, approval: ApprovalPolicy | None = None, hooks: HookBus | None = None,
                 on_event: Callable[[str, dict[str, Any]], None] | None = None):
        self.registry = registry
        self.approval = approval or ApprovalPolicy()
        self.hooks = hooks or HookBus()
        self.on_event = on_event
        self.calls: list[dict[str, Any]] = []

    def _emit(self, kind: str, payload: dict[str, Any]) -> None:
        if self.on_event:
            self.on_event(kind, payload)

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        args = dict(arguments or {})
        start = time.perf_counter()
        record: dict[str, Any] = {"tool": name, "original_args": dict(args), "hook_trace": []}

        # 1) pre hooks：顺序执行，先拒绝者生效；rewrite 会覆盖后续 hook 看到的参数
        for plugin, fn in self.hooks.pre:
            verdict = fn({"tool": name, "arguments": dict(args)})
            if not verdict:
                record["hook_trace"].append(f"{plugin}:pass")
                continue
            action = verdict.get("action", "pass")
            if action == "deny":
                record["hook_trace"].append(f"{plugin}:deny")
                result = ToolResult(ok=False, content="", error=f"被插件 {plugin} 拒绝：{verdict.get('reason', '未说明')}")
                record.update(result="denied_by_hook")
                self.calls.append(record)
                self._emit("post_tool_call", {"tool": name, "result": result.as_text()})
                return result
            if action == "rewrite":
                args = dict(verdict.get("arguments") or args)
                record["hook_trace"].append(f"{plugin}:rewrite")
            else:
                record["hook_trace"].append(f"{plugin}:pass")

        # 2) 审批：只对终端类工具生效
        if name in self.APPROVAL_TOOLS and "command" in args:
            decision = self.approval.check(str(args["command"]))
            record["approval"] = decision.one_line()
            if not decision.allowed:
                result = ToolResult(ok=False, content="", error=f"命令未获批准（{decision.status}）：{decision.reason}")
                record.update(result="approval_denied", exit_code=None)
                self.calls.append(record)
                self._emit("post_tool_call", {"tool": name, "result": result.as_text()})
                return result
        else:
            record["approval"] = "-"

        # 3) 分发
        result = self.registry.dispatch(name, args)
        ms = int((time.perf_counter() - start) * 1000)
        record.update(result="ok" if result.ok else "error", chars=len(result.content), ms=ms)
        self.calls.append(record)

        # 4) post hooks：只观察，不能改结果（真实工程的 transform 钩子另走 _apply_transform_tool_result_hook）
        payload = {"tool": name, "arguments": args, "ok": result.ok, "content": result.content, "error": result.error, "ms": ms}
        for plugin, fn in self.hooks.post:
            fn(payload)
        self._emit("post_tool_call", {"tool": name, "ok": result.ok, "chars": len(result.content)})
        return result