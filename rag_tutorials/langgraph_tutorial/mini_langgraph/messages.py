# -*- coding: utf-8 -*-
"""mini_langgraph.messages —— 离线消息协议与 add_messages reducer。

真实侧消息来自 ``langchain_core.messages``（HumanMessage / AIMessage / ToolMessage /
SystemMessage / RemoveMessage），reducer 在 ``langgraph/graph/message.py: add_messages``。
mini 用纯 dataclass 复刻离线场景需要的字段：

- 公共字段：``content: str``、``id: str``（默认 uuid4().hex，真实是 UUID 字符串）、``name: str | None``；
- AIMessage 额外：``tool_calls: list[dict]``（每项 ``{"name","args","id","type":"tool_call"}``）、
  ``usage_metadata``、``response_metadata``；
- ToolMessage 额外：``tool_call_id: str``、``status``（"success" / "error"）。

add_messages 语义（与真实一致）：按 ``id`` 合账——同 id 的 new 消息替换旧消息；``RemoveMessage``
按 id 删除；列表按顺序追加；``dict`` 会按 ``role`` 转成消息对象。
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Annotated, Any, ClassVar, Iterable, Sequence, TypedDict

from .types import Send  # noqa: F401  (保持模块依赖方向清晰)


def _new_id() -> str:
    return uuid.uuid4().hex


@dataclass
class BaseMessage:
    content: str = ""
    id: str = field(default_factory=_new_id)
    name: str | None = None
    additional_kwargs: dict = field(default_factory=dict)
    response_metadata: dict = field(default_factory=dict)
    type: ClassVar[str] = "base"

    def to_dict(self) -> dict:
        d = {"type": self.type, "content": self.content, "id": self.id, "name": self.name}
        extra = {k: v for k, v in self.__dict__.items() if k not in ("content", "id", "name", "type")}
        d.update(extra)
        return d


@dataclass
class HumanMessage(BaseMessage):
    type: ClassVar[str] = "human"


@dataclass
class SystemMessage(BaseMessage):
    type: ClassVar[str] = "system"


@dataclass
class AIMessage(BaseMessage):
    tool_calls: list = field(default_factory=list)
    usage_metadata: dict | None = None
    type: ClassVar[str] = "ai"

    def __post_init__(self) -> None:
        if self.tool_calls is None:
            self.tool_calls = []


@dataclass
class ToolMessage(BaseMessage):
    tool_call_id: str = ""
    status: str = "success"
    type: ClassVar[str] = "tool"


@dataclass
class RemoveMessage:
    """删除指定 id 的消息（真实 replaceMessages 语义）。"""

    id: str
    type: ClassVar[str] = "remove"


AnyMessage = HumanMessage | AIMessage | ToolMessage | SystemMessage

_ROLE_TO_CLASS = {
    "human": HumanMessage, "user": HumanMessage,
    "ai": AIMessage, "assistant": AIMessage,
    "tool": ToolMessage,
    "system": SystemMessage, "developer": SystemMessage,
}


def convert_to_message(m: Any) -> Any:
    """dict → 消息对象；已是消息或 RemoveMessage 原样返回。"""
    if isinstance(m, (BaseMessage, RemoveMessage)):
        return m
    if isinstance(m, dict):
        role = m.get("role") or m.get("type")
        if role == "remove":
            return RemoveMessage(id=m["id"])
        cls = _ROLE_TO_CLASS.get(role)
        if cls is None:
            raise ValueError(f"Unsupported message role/type: {role!r}")
        kwargs = {k: v for k, v in m.items() if k not in ("role", "type")}
        if cls is ToolMessage:
            kwargs.setdefault("tool_call_id", m.get("tool_call_id", ""))
        if cls is AIMessage:
            kwargs.setdefault("tool_calls", m.get("tool_calls") or [])
        return cls(**kwargs)
    raise ValueError(f"Expected message or dict, got {type(m).__name__}")


def convert_to_messages(items: Iterable[Any]) -> list:
    return [convert_to_message(m) for m in items]


def add_messages(left: Sequence[Any] | None = None, right: Sequence[Any] | Any | None = None):
    """messages 通道的 reducer。

    真实侧 ``add_messages`` 允许无参调用返回一个 reducer 闭包；这里完整复刻两种用法：
    - ``add_messages(left, right)`` 直接合并；
    - ``add_messages()`` 返回 ``merge(left, right)`` 闭包。
    """
    if left is None and right is None:
        def _reducer(a, b):
            return add_messages(a, b)
        return _reducer
    if right is None:
        return list(left) if left is not None else []
    if isinstance(right, (str, bytes)) or not isinstance(right, (list, tuple)):
        right = [right]
    result: list = [convert_to_message(m) for m in (left or [])]
    index = {getattr(m, "id", None): i for i, m in enumerate(result)}
    for raw in right:
        m = convert_to_message(raw)
        if isinstance(m, RemoveMessage):
            if m.id in index:
                i = index.pop(m.id)
                result[i] = None
            continue
        mid = getattr(m, "id", None)
        if mid is not None and mid in index:
            i = index[mid]
            result[i] = m
        else:
            if mid is not None:
                index[mid] = len(result)
            result.append(m)
    return [m for m in result if m is not None]


def message_to_dict(m: Any) -> dict:
    """转成快照友好的字典（role: user/assistant/tool/system）。"""
    if isinstance(m, dict):
        return m
    role = {"human": "user", "ai": "assistant", "tool": "tool", "system": "system"}.get(m.type, m.type)
    d: dict[str, Any] = {"role": role, "content": m.content}
    if isinstance(m, AIMessage) and m.tool_calls:
        d["tool_calls"] = m.tool_calls
    if isinstance(m, ToolMessage):
        d["tool_call_id"] = m.tool_call_id
    if getattr(m, "name", None):
        d["name"] = m.name
    return d


def messages_to_dicts(messages: Sequence[Any]) -> list[dict]:
    return [message_to_dict(m) for m in messages]


class MessagesState(TypedDict):
    """真实侧 ``langgraph.graph.MessagesState``：只有一个 messages 字段，reducer 为 add_messages。"""

    messages: Annotated[list, add_messages]


__all__ = [
    "BaseMessage", "HumanMessage", "SystemMessage", "AIMessage", "ToolMessage", "RemoveMessage",
    "AnyMessage", "add_messages", "convert_to_message", "convert_to_messages",
    "message_to_dict", "messages_to_dicts", "MessagesState",
]