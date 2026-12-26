"""mini_haystack/tools.py —— Tool / @tool / Toolset（函数工具的 JSON Schema 描述与调用）。

对齐真实 haystack 3.6.0 ``haystack.tools``：
- ``Tool(name, description, parameters, function)`` 数据类：``invoke(**kwargs)`` 调用函数，异常包成
  ``ToolInvocationError``；``parameters`` 是 JSON Schema（``{"type":"object","properties":{...},"required":[...]}``）；
- ``@tool`` 装饰器 / ``create_tool_from_function(fn)``：从函数签名与 docstring 生成 ``Tool``；
  ``Annotated[T, "描述"]`` 的第二元参数作为参数说明，无默认值的参数进 ``required``；
- ``Toolset(tools)``：工具集合，支持 ``__iter__``/``__len__``/``__getitem__``。

mini 的简化：不做 ``outputs_to_string`` / ``inputs_from_state`` / ``outputs_to_state``、不做序列化往返；
3.6.0 中已没有 ``ToolInvoker`` 组件（工具调用内嵌在 ``Agent`` 循环里），mini 同样不提供。
"""
from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Annotated, Any, Callable, get_args, get_origin, get_type_hints

from .errors import ComponentError

_JSON_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}


class ToolInvocationError(Exception):
    pass


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)
    function: Callable[..., Any] | None = None

    def invoke(self, **kwargs: Any) -> Any:
        if self.function is None:
            raise ToolInvocationError(f"Tool '{self.name}' has no function to invoke.")
        required = self.parameters.get("required", [])
        missing = [k for k in required if k not in kwargs]
        if missing:
            raise ToolInvocationError(f"Tool '{self.name}' missing required parameters: {missing}")
        try:
            return self.function(**kwargs)
        except Exception as e:
            raise ToolInvocationError(f"Failed to invoke tool '{self.name}': {e}") from e

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description, "parameters": self.parameters}


class Toolset:
    def __init__(self, tools: list[Tool]) -> None:
        names = [t.name for t in tools]
        if len(set(names)) != len(names):
            raise ComponentError("Tool names must be unique within a Toolset.")
        self.tools = list(tools)

    def __iter__(self):
        return iter(self.tools)

    def __len__(self) -> int:
        return len(self.tools)

    def __getitem__(self, idx: int) -> Tool:
        return self.tools[idx]


def _json_schema_for_annotation(tp: Any) -> dict[str, Any]:
    origin = get_origin(tp)
    if origin is Annotated:
        tp = get_args(tp)[0]
    if tp in _JSON_TYPES:
        return {"type": _JSON_TYPES[tp]}
    return {"type": "string"}


def create_tool_from_function(function: Callable[..., Any], name: str | None = None, description: str | None = None) -> Tool:
    hints = get_type_hints(function, include_extras=True)
    sig = inspect.signature(function)
    properties: dict[str, Any] = {}
    required: list[str] = []
    for pname, p in sig.parameters.items():
        ann = hints.get(pname, str)
        desc = None
        if get_origin(ann) is Annotated:
            args = get_args(ann)
            ann = args[0]
            desc = str(args[1]) if len(args) > 1 else None
        prop = _json_schema_for_annotation(ann)
        if desc:
            prop["description"] = desc
        if p.default is not inspect.Parameter.empty:
            prop["default"] = p.default
        else:
            required.append(pname)
        properties[pname] = prop
    params: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        params["required"] = required
    return Tool(
        name=name or function.__name__,
        description=description or (inspect.getdoc(function) or "").split("\n")[0],
        parameters=params,
        function=function,
    )


def tool(*args: Any, **kwargs: Any) -> Any:
    def decorate(fn: Callable[..., Any]) -> Tool:
        return create_tool_from_function(fn, **kwargs)

    if args and callable(args[0]) and not kwargs:
        return decorate(args[0])
    return decorate