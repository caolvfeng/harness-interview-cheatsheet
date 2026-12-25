"""消息、工具调用与模型响应等基础类型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class Message:
    role: Role
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None

    def text_preview(self, limit: int = 120) -> str:
        text = self.content.replace("\n", " ")
        return text if len(text) <= limit else text[: limit - 3] + "..."


@dataclass
class SystemMessage(Message):
    role: Role = "system"


@dataclass
class HumanMessage(Message):
    role: Role = "user"


@dataclass
class AIMessage(Message):
    role: Role = "assistant"


@dataclass
class ToolMessage(Message):
    tool_call_id: str | None = None
    name: str | None = None
    role: Role = "tool"
    is_error: bool = False


@dataclass
class ModelResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


@dataclass
class ToolResult:
    content: str
    is_error: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)