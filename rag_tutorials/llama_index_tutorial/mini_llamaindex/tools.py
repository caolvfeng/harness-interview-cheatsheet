"""tools.py —— RAG 组成 11（工具 Tools）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/tools/types.py              —— BaseTool / ToolMetadata / ToolOutput
- llama_index/core/tools/function_tool.py      —— FunctionTool
- llama_index/core/tools/query_engine_tool.py —— QueryEngineTool
- llama_index/core/tools/retriever_tool.py    —— RetrieverTool

mini 版简化：
- 真实 FunctionTool 用 Pydantic 模型描述参数 schema、支持 async fn 与工具回调；
  mini 版只从 ``inspect.signature`` 生成简版 JSON schema（参数类型一律记为 string）；
- 真实工具支持 ``resolve_fn`` 与流式输出；mini 版直接同步调用并把返回值 ``str`` 化。
"""
from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass
class ToolMetadata:
    """工具元数据（对齐 ``tools/types.py`` 的 ToolMetadata）。"""

    name: str
    description: str
    parameters: dict = field(default_factory=dict)


@dataclass
class ToolOutput:
    """工具调用输出（对齐 ``tools/types.py`` 的 ToolOutput）。"""

    content: str
    tool_name: str
    raw_output: Any = None


class BaseTool:
    """工具抽象基类（对齐 ``tools/types.py`` 的 BaseTool）。"""

    metadata: ToolMetadata

    def call(self, *args: Any, **kwargs: Any) -> ToolOutput:
        raise NotImplementedError

    @property
    def name(self) -> str:
        return self.metadata.name

    @property
    def description(self) -> str:
        return self.metadata.description


def _schema_from_signature(fn: Callable) -> dict:
    """从函数签名生成简版参数 schema（mini 版简化：类型一律记为 string）。"""
    sig = inspect.signature(fn)
    properties: dict[str, dict] = {}
    required: list[str] = []
    for param_name, param in sig.parameters.items():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        properties[param_name] = {"type": "string"}
        if param.default is inspect.Parameter.empty:
            required.append(param_name)
    return {"type": "object", "properties": properties, "required": required}


class FunctionTool(BaseTool):
    """包装普通 Python 函数的工具（对齐 ``tools/function_tool.py``）。"""

    def __init__(self, fn: Callable, metadata: ToolMetadata) -> None:
        self.fn = fn
        self.metadata = metadata

    @classmethod
    def from_defaults(cls, fn: Callable, name: Optional[str] = None,
                       description: Optional[str] = None) -> "FunctionTool":
        """按函数名与 docstring 缺省填元数据，签名生成参数 schema。"""
        tool_name = name or fn.__name__
        docstring = (fn.__doc__ or "").strip()
        tool_description = description or (docstring.split("\n")[0] if docstring else "")
        metadata = ToolMetadata(
            name=tool_name,
            description=tool_description,
            parameters=_schema_from_signature(fn),
        )
        return cls(fn=fn, metadata=metadata)

    def call(self, **kwargs: Any) -> ToolOutput:
        raw_output = self.fn(**kwargs)
        return ToolOutput(content=str(raw_output), tool_name=self.metadata.name, raw_output=raw_output)


class QueryEngineTool(BaseTool):
    """包装查询引擎的工具（对齐 ``tools/query_engine_tool.py``）。"""

    def __init__(self, query_engine: Any, metadata: ToolMetadata) -> None:
        self._query_engine = query_engine
        self.metadata = metadata

    @classmethod
    def from_defaults(cls, query_engine: Any, name: str, description: str) -> "QueryEngineTool":
        metadata = ToolMetadata(name=name, description=description)
        return cls(query_engine=query_engine, metadata=metadata)

    @property
    def query_engine(self) -> Any:
        return self._query_engine

    def call(self, query: str) -> ToolOutput:
        response = self._query_engine.query(query)
        return ToolOutput(content=response.response, tool_name=self.metadata.name, raw_output=response)


class RetrieverTool(BaseTool):
    """包装检索器的工具（对齐 ``tools/retriever_tool.py``）。"""

    def __init__(self, retriever: Any, metadata: ToolMetadata) -> None:
        self._retriever = retriever
        self.metadata = metadata

    @classmethod
    def from_defaults(cls, retriever: Any, name: str, description: str) -> "RetrieverTool":
        metadata = ToolMetadata(name=name, description=description)
        return cls(retriever=retriever, metadata=metadata)

    @property
    def retriever(self) -> Any:
        return self._retriever

    def call(self, query: str) -> ToolOutput:
        nodes = self._retriever.retrieve(query)
        content = "\n\n".join(f"[{i + 1}] {node.node.text}" for i, node in enumerate(nodes))
        return ToolOutput(content=content, tool_name=self.metadata.name, raw_output=nodes)
