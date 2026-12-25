"""消息模型：与 LangGraph/LangChain 消息形态同构的最小实现。

真实 DeerFlow 使用 langchain_core.messages 的 HumanMessage/AIMessage/ToolMessage；
mini_deerflow 用标准库 dataclass 保留同一组字段契约，便于离线观察状态流转。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


def estimate_tokens(text: str) -> int:
    """确定性 token 估算：中文字符按 1 token，英文按 4 字符 1 token。

    真实系统的 token 计数依赖具体模型 tokenizer；教学实现只要求可复现、单调。
    """
    if not text:
        return 0
    cjk = sum(1 for ch in text if ord(ch) > 0x2E80)
    other = len(text) - cjk
    return cjk + max(1, (other + 3) // 4)


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "args": dict(self.args)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolCall":
        return cls(id=data["id"], name=data["name"], args=dict(data.get("args") or {}))


@dataclass
class BaseMessage:
    content: str = ""
    name: str | None = None
    id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    role: str = "base"

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "name": self.name,
            "id": self.id,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BaseMessage":
        role = data.get("role", "base")
        target = {
            "system": SystemMessage,
            "human": HumanMessage,
            "ai": AIMessage,
            "tool": ToolMessage,
        }.get(role, BaseMessage)
        if target is AIMessage:
            return AIMessage(
                content=data.get("content", ""),
                name=data.get("name"),
                id=data.get("id"),
                metadata=dict(data.get("metadata") or {}),
                tool_calls=[ToolCall.from_dict(t) for t in data.get("tool_calls") or []],
                usage=dict(data.get("usage") or {}),
                finish_reason=data.get("finish_reason"),
            )
        if target is ToolMessage:
            return ToolMessage(
                content=data.get("content", ""),
                name=data.get("name"),
                id=data.get("id"),
                metadata=dict(data.get("metadata") or {}),
                tool_call_id=data.get("tool_call_id", ""),
                is_error=bool(data.get("is_error", False)),
            )
        return target(
            content=data.get("content", ""),
            name=data.get("name"),
            id=data.get("id"),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class SystemMessage(BaseMessage):
    role: str = "system"


@dataclass
class HumanMessage(BaseMessage):
    role: str = "human"


@dataclass
class AIMessage(BaseMessage):
    role: str = "ai"
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    finish_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "tool_calls": [t.to_dict() for t in self.tool_calls],
                "usage": dict(self.usage),
                "finish_reason": self.finish_reason,
            }
        )
        return data


@dataclass
class ToolMessage(BaseMessage):
    role: str = "tool"
    tool_call_id: str = ""
    is_error: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update({"tool_call_id": self.tool_call_id, "is_error": self.is_error})
        return data


def add_messages(left: list[BaseMessage], right: Iterable[BaseMessage]) -> list[BaseMessage]:
    """LangGraph 风格的消息归约器：同一 id 覆盖，否则追加，保持稳定顺序。"""
    merged: list[BaseMessage] = list(left)
    index = {m.id: i for i, m in enumerate(merged) if m.id}
    for msg in right:
        if msg.id and msg.id in index:
            merged[index[msg.id]] = msg
        else:
            if msg.id:
                index[msg.id] = len(merged)
            merged.append(msg)
    return merged


def messages_to_dicts(messages: Iterable[BaseMessage]) -> list[dict[str, Any]]:
    return [m.to_dict() for m in messages]


def messages_from_dicts(items: Iterable[dict[str, Any]]) -> list[BaseMessage]:
    return [BaseMessage.from_dict(item) for item in items]


def total_tokens(messages: Iterable[BaseMessage]) -> int:
    total = 0
    for m in messages:
        total += 4 + estimate_tokens(m.content) + estimate_tokens(m.name or "")
        if isinstance(m, AIMessage):
            for call in m.tool_calls:
                total += 4 + estimate_tokens(call.name) + estimate_tokens(str(call.args))
    return total