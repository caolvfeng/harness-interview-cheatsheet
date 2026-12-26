# -*- coding: utf-8 -*-
"""mini_langgraph.tools —— 离线工具定义（对应真实侧 ``langchain_core.tools`` 的 Tool / @tool 子集）。

LangGraph 本身不自带工具模型：真实 ``ToolNode`` 接收 ``BaseTool`` 列表（可用 ``@tool`` 装饰普通函数得到）。
mini 零依赖，因此提供一个最小 ``Tool`` dataclass 与 ``@tool`` 装饰器：
- 从函数签名（参数名 + 注解）生成 JSON Schema 风格的 ``parameters``；
- docstring 第一行作为 ``description``；
- ``tool_to_openai_schema(tool)`` 生成 {"type":"function","function":{...}}，便于喂给脚本化模型。
"""
from __future__ import annotations

import inspect
import typing
from dataclasses import dataclass, field
from typing import Any, Callable

_PY_TO_JSON = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}


@dataclass
class Tool:
    name: str
    description: str = ""
    func: Callable = None
    parameters: dict = field(default_factory=dict)

    def invoke(self, args: dict) -> Any:
        return self.func(**(args or {}))


def _json_type(annotation: Any) -> str:
    return _PY_TO_JSON.get(annotation, "string")


def tool(func: Callable) -> Tool:
    """装饰器：``@tool`` 把函数变成 ``Tool``；名字取函数名，描述取 docstring 首行。"""
    sig = inspect.signature(func)
    props: dict[str, dict] = {}
    required: list[str] = []
    for pname, p in sig.parameters.items():
        props[pname] = {"type": _json_type(p.annotation)}
        if p.default is inspect._empty:
            required.append(pname)
        else:
            props[pname]["default"] = p.default
    desc = (inspect.getdoc(func) or "").splitlines()[0] if inspect.getdoc(func) else ""
    return Tool(name=func.__name__, description=desc, func=func,
                parameters={"type": "object", "properties": props, "required": required})


def tool_to_openai_schema(t: Tool | Callable) -> dict:
    """``Tool`` → OpenAI function-calling schema（脚本化模型据此决定 tool_calls 参数）。"""
    if not isinstance(t, Tool):
        t = tool(t)
    return {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}


def normalize_tools(tools: list) -> dict[str, Tool]:
    out: dict[str, Tool] = {}
    for t in tools:
        if isinstance(t, Tool):
            out[t.name] = t
        elif callable(t):
            tt = tool(t)
            out[tt.name] = tt
        else:
            raise TypeError(f"Unsupported tool object: {t!r}")
    return out


__all__ = ["Tool", "tool", "tool_to_openai_schema", "normalize_tools"]