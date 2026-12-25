"""mini_hermes.registry —— 工具注册表：导入即注册、check_fn 门控、统一错误包装。

真实源码：tools/registry.py（register / discover_builtin_tools / _TOOL_MODULES / check_fn 缓存 /
_MAX_TOOL_ERROR_CHARS=2048）、tools/calls.py（_AGENT_LOOP_TOOLS = {todo_list, memory, session_search, delegate_task}）。
讲义第 18 章逐段讲。
"""
from __future__ import annotations

import inspect
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

MAX_TOOL_ERROR_CHARS = 2048
# 四个 agent 级拦截工具：不走注册表，由循环/内联执行器直接处理（因为它们读写 agent 自身状态）
AGENT_LOOP_TOOLS = frozenset({"todo_list", "memory", "session_search", "delegate_task"})


class MissingRegistrationError(RuntimeError):
    pass


@dataclass
class ToolEntry:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., Any]
    check_fn: Callable[[], bool] | None = None
    toolset: str = "core"
    source: str = "builtin"          # builtin | plugin | mcp
    check_fn_ttl: float = 30.0

    def schema(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description, "parameters": self.parameters or {"type": "object", "properties": {}}}


@dataclass
class ToolResult:
    ok: bool
    content: str
    error: str | None = None
    truncated: bool = False

    def as_text(self) -> str:
        return self.content if self.ok else f"Error: {self.error}"


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolEntry] = {}
        self._check_cache: dict[str, tuple[float, bool, str]] = {}
        self.clock = 0.0
        self.dispatch_log: list[dict[str, Any]] = []

    # ── 注册 ─────────────────────────────────────────────────────────────
    def register(self, name: str, *, description: str, handler: Callable[..., Any], parameters: dict[str, Any] | None = None,
                 check_fn: Callable[[], bool] | None = None, toolset: str = "core", source: str = "builtin") -> ToolEntry:
        if name in self._tools:
            raise ValueError(f"工具名重复注册: {name}")
        entry = ToolEntry(name=name, description=description, parameters=parameters or {"type": "object", "properties": {}},
                          handler=handler, check_fn=check_fn, toolset=toolset, source=source)
        self._tools[name] = entry
        return entry

    def tool(self, name: str, *, description: str, parameters: dict[str, Any] | None = None, check_fn: Callable[[], bool] | None = None,
             toolset: str = "core", source: str = "builtin"):
        def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.register(name, description=description, handler=fn, parameters=parameters, check_fn=check_fn, toolset=toolset, source=source)
            return fn
        return deco

    def unregister(self, name: str) -> bool:
        """MCP 断线时动态摘除工具（第 22 章）。"""
        self._check_cache.pop(name, None)
        return self._tools.pop(name, None) is not None

    # ── 导入即注册的发现流程 ─────────────────────────────────────────────
    def discover(self, modules: Iterable[Any]) -> list[str]:
        """每个工具模块暴露 TOOL_NAMES 与 register(registry)；少登记一个就会被 just check 拦住。"""
        registered: list[str] = []
        for mod in modules:
            declared = tuple(getattr(mod, "TOOL_NAMES", ()))
            if not declared:
                continue
            mod.register(self)
            missing = [n for n in declared if n not in self._tools]
            if missing:
                raise MissingRegistrationError(f"{getattr(mod, '__name__', mod)} 声明了 {declared}，但缺登记 {missing}")
            registered.extend(declared)
        return registered

    # ── 可用性：check_fn 带 TTL 缓存，异常按不可用处理 ───────────────────
    def check_status(self, name: str) -> tuple[bool, str]:
        entry = self._tools.get(name)
        if entry is None:
            return False, "unknown_tool"
        if entry.check_fn is None:
            return True, "no_check"
        cached = self._check_cache.get(name)
        if cached and cached[0] > self.clock:
            return cached[1], cached[2]
        try:
            ok = bool(entry.check_fn())
            reason = "ok" if ok else "check_fn_false"
        except Exception as exc:  # check_fn 抛异常 → 该工具不可用，但不拖垮其他工具
            ok, reason = False, f"check_fn_error:{type(exc).__name__}"
        self._check_cache[name] = (self.clock + entry.check_fn_ttl, ok, reason)
        return ok, reason

    def invalidate_checks(self) -> None:
        self._check_cache.clear()

    def available(self) -> list[str]:
        return [n for n in self._tools if self.check_status(n)[0]]

    def unavailable(self) -> dict[str, str]:
        return {n: self.check_status(n)[1] for n in self._tools if not self.check_status(n)[0]}

    # ── schema 与分发 ─────────────────────────────────────────────────────
    def schema(self, name: str) -> dict[str, Any]:
        return self._tools[name].schema()

    def schemas(self, names: list[str] | None = None) -> list[dict[str, Any]]:
        targets = names if names is not None else self.available()
        return [self._tools[n].schema() for n in targets if n in self._tools]

    def dispatch(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        arguments = arguments or {}
        entry = self._tools.get(name)
        if entry is None:
            res = ToolResult(ok=False, content="", error=f"未知工具: {name}")
        elif not self.check_status(name)[0]:
            res = ToolResult(ok=False, content="", error=f"工具 {name} 当前不可用（{self.check_status(name)[1]}）")
        else:
            try:
                value = entry.handler(**arguments)
                text = value if isinstance(value, str) else str(value)
                res = ToolResult(ok=True, content=text)
            except TypeError as exc:
                res = ToolResult(ok=False, content="", error=self._bound(f"参数错误: {exc}"))
            except Exception as exc:  # 统一包装：任何工具异常都不能把循环炸掉
                res = ToolResult(ok=False, content="", error=self._bound(f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=2)}"))
        self.dispatch_log.append({"name": name, "ok": res.ok, "chars": len(res.content), "error": res.error})
        return res

    @staticmethod
    def _bound(text: str) -> str:
        if len(text) <= MAX_TOOL_ERROR_CHARS:
            return text
        return text[:MAX_TOOL_ERROR_CHARS - 14] + "… [truncated]"

    def describe(self) -> list[dict[str, Any]]:
        return [{"name": e.name, "toolset": e.toolset, "source": e.source,
                 "check": self.check_status(e.name)[0], "why": self.check_status(e.name)[1]} for e in self._tools.values()]

    @property
    def entries(self) -> dict[str, ToolEntry]:
        return dict(self._tools)