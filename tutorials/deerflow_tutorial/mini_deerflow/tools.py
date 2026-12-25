"""工具注册表：来源合并、JSON Schema 校验、错误包装、回执与延迟发现。

真实 DeerFlow 的 tools/tools.py::get_available_tools 合并 built-in、configured、MCP 三类工具，
并由中间件处理 tool call、tool receipt、错误处理与 tool search。这里保留相同的核心契约。
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable


class ToolError(RuntimeError):
    def __init__(self, code: str, message: str, *, retryable: bool = False, details: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": str(self), "retryable": self.retryable, "details": self.details}


class ToolValidationError(ToolError):
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__("invalid_arguments", message, retryable=False, details=details)


class ToolNotFoundError(ToolError):
    def __init__(self, name: str) -> None:
        super().__init__("tool_not_found", f"工具不存在：{name}", retryable=False, details={"tool": name})


@dataclass
class ToolResult:
    ok: bool
    content: str
    error: dict[str, Any] | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "content": self.content, "error": copy.deepcopy(self.error), "meta": dict(self.meta)}

    @classmethod
    def fail(cls, error: ToolError | dict[str, Any], *, meta: dict[str, Any] | None = None) -> "ToolResult":
        payload = error.to_dict() if isinstance(error, ToolError) else dict(error)
        return cls(ok=False, content="", error=payload, meta=dict(meta or {}))


def _validate_value(value: Any, schema: dict[str, Any], path: str, errors: list[str]) -> None:
    expected = schema.get("type")
    mapping = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    if expected:
        py_type = mapping.get(expected)
        if py_type is not None:
            # bool 是 int 的子类，需要显式排除
            bad_bool = expected in ("integer", "number") and isinstance(value, bool)
            if bad_bool or not isinstance(value, py_type):
                errors.append(f"{path}: 期望 {expected}，得到 {type(value).__name__}")
                return
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: 必须是 {schema['enum']} 之一")
    if expected == "object":
        required = schema.get("required") or []
        for key in required:
            if key not in value:
                errors.append(f"{path}.{key}: 缺少必填字段")
        props = schema.get("properties") or {}
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}.{key}: 不允许的额外字段")
        for key, sub_schema in props.items():
            if key in value:
                _validate_value(value[key], sub_schema, f"{path}.{key}", errors)
    elif expected == "array" and "items" in schema:
        for idx, item in enumerate(value):
            _validate_value(item, schema["items"], f"{path}[{idx}]", errors)


def validate_arguments(args: dict[str, Any], schema: dict[str, Any]) -> None:
    if not isinstance(args, dict):
        raise ToolValidationError("参数必须是 object")
    errors: list[str] = []
    _validate_value(args, schema, "args", errors)
    if errors:
        raise ToolValidationError("；".join(errors), details={"violations": errors})


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[dict[str, Any], Any], Any]
    source: str = "configured"
    concurrency_safe: bool = True
    requires_approval: bool = False
    deferred: bool = False
    tags: tuple[str, ...] = ()

    def schema(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": copy.deepcopy(self.parameters),
            "source": self.source,
            "concurrency_safe": self.concurrency_safe,
            "requires_approval": self.requires_approval,
            "deferred": self.deferred,
        }

    def signature_hash(self) -> str:
        raw = json.dumps(
            {"name": self.name, "description": self.description, "parameters": self.parameters},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
        self.receipts: dict[str, ToolResult] = {}
        self.call_log: list[dict[str, Any]] = []

    def register(self, tool: Tool, *, replace: bool = False) -> None:
        if tool.name in self._tools and not replace:
            raise ValueError(f"工具重复注册：{tool.name}")
        self._tools[tool.name] = tool

    def extend(self, tools: list[Tool], *, replace: bool = False) -> None:
        for tool in tools:
            self.register(tool, replace=replace)

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise ToolNotFoundError(name)
        return self._tools[name]

    def names(self, *, include_deferred: bool = False) -> list[str]:
        return sorted(n for n, t in self._tools.items() if include_deferred or not t.deferred)

    def schemas(self, *, include_deferred: bool = False) -> list[dict[str, Any]]:
        return [self._tools[n].schema() for n in self.names(include_deferred=include_deferred)]

    def by_source(self) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = {}
        for name in self.names(include_deferred=True):
            grouped.setdefault(self._tools[name].source, []).append(name)
        return {k: sorted(v) for k, v in grouped.items()}

    def search(self, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """延迟工具发现：按名称/描述/标签的确定性词项重叠排序。"""
        terms = {t for t in query.lower().replace("_", " ").replace("-", " ").split() if t}
        scored: list[tuple[int, str]] = []
        for name, tool in self._tools.items():
            if not tool.deferred:
                continue
            haystack = f"{name} {tool.description} {' '.join(tool.tags)}".lower()
            score = sum(1 for term in terms if term in haystack)
            if score > 0:
                scored.append((score, name))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [
            {"name": self._tools[name].name, "description": self._tools[name].description, "score": score}
            for score, name in scored[:limit]
        ]

    def invoke(
        self,
        name: str,
        args: dict[str, Any] | None,
        ctx: Any = None,
        *,
        call_id: str | None = None,
        approval: str | None = None,
    ) -> ToolResult:
        """执行工具；call_id 存在时提供幂等回执，重复调用直接返回首次结果。"""
        if call_id and call_id in self.receipts:
            cached = self.receipts[call_id]
            self.call_log.append({"tool": name, "call_id": call_id, "cached": True, "ok": cached.ok})
            return copy.deepcopy(cached)

        try:
            tool = self.get(name)
        except ToolError as exc:
            result = ToolResult.fail(exc, meta={"tool": name, "call_id": call_id})
            return result

        if tool.requires_approval and approval != "approved":
            denied = ToolError(
                "approval_required" if approval is None else "approval_denied",
                f"工具 {name} 需要人工批准",
                retryable=False,
            )
            result = ToolResult.fail(denied, meta={"tool": name, "call_id": call_id, "source": tool.source})
            self.call_log.append({"tool": name, "call_id": call_id, "cached": False, "ok": False})
            if call_id:
                self.receipts[call_id] = result
            return result

        try:
            validate_arguments(args or {}, tool.parameters)
        except ToolError as exc:
            result = ToolResult.fail(exc, meta={"tool": name, "call_id": call_id, "source": tool.source})
            self.call_log.append({"tool": name, "call_id": call_id, "cached": False, "ok": False})
            if call_id:
                self.receipts[call_id] = result
            return result

        try:
            raw = tool.handler(dict(args or {}), ctx)
            if isinstance(raw, ToolResult):
                result = raw
            else:
                result = ToolResult(ok=True, content=raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False, sort_keys=True))
            result.meta.setdefault("tool", name)
            result.meta.setdefault("source", tool.source)
            result.meta.setdefault("call_id", call_id)
        except ToolError as exc:
            result = ToolResult.fail(exc, meta={"tool": name, "call_id": call_id, "source": tool.source})
        except Exception as exc:  # 未预期异常也要转成契约化错误，不能击穿 run loop
            result = ToolResult.fail(
                ToolError("tool_execution_failed", f"{type(exc).__name__}: {exc}", retryable=False),
                meta={"tool": name, "call_id": call_id, "source": tool.source},
            )
        if call_id:
            self.receipts[call_id] = copy.deepcopy(result)
        self.call_log.append(
            {"tool": name, "call_id": call_id, "cached": False, "ok": result.ok, "error": (result.error or {}).get("code")}
        )
        return result


def echo_tool() -> Tool:
    return Tool(
        name="echo",
        description="原样返回输入文本",
        parameters={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        handler=lambda args, ctx: args["text"],
        source="builtin",
        tags=("debug",),
    )


def calculator_tool() -> Tool:
    def _calc(args: dict[str, Any], ctx: Any) -> str:
        a, b, op = args["a"], args["b"], args["op"]
        if op == "add":
            return str(a + b)
        if op == "sub":
            return str(a - b)
        if op == "mul":
            return str(a * b)
        if op == "div":
            if b == 0:
                raise ToolError("division_by_zero", "除数不能为 0", retryable=False)
            return str(a / b)
        raise ToolError("unsupported_op", f"不支持的操作：{op}", retryable=False)

    return Tool(
        name="calculator",
        description="对两个数字做四则运算",
        parameters={
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
                "op": {"type": "string", "enum": ["add", "sub", "mul", "div"]},
            },
            "required": ["a", "b", "op"],
            "additionalProperties": False,
        },
        handler=_calc,
        source="builtin",
        tags=("math", "numbers"),
    )