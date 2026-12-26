"""mini_haystack/generators.py —— MockChatGenerator（确定性、离线、可循环/可编程回复）。

对齐真实 haystack 3.6.0 ``haystack.components.generators.chat.mock.MockChatGenerator``：
- 四种模式：固定回复 / 循环回复（列表轮转）/ ``response_fn`` 动态生成 / 默认回显（echo 最后一条有文本的消息）；
- ``run(messages, streaming_callback=None, generation_kwargs=None, *, tools=None, tools_strict=None)``
  → ``{"replies": [ChatMessage]}``；``messages`` 可以是 ``list[ChatMessage]`` 或 ``list[str]``/``list[dict]``（mini 只做
  str → user 归一）；
- 每条回复的 meta：``{"model", "index": 0, "finish_reason": "tool_calls"|"stop", "usage": {...}}``（再并入 init 的
  ``meta``，最后并入回复自身 meta）；
- 流式：按 ``\\s*\\S+\\s*|\\s+`` 把回复文本切词成 ``StreamingChunk`` 逐个回调。

mini 简化：不实现 ``delay`` 与 ``run_async`` 的真异步；``tools`` 参数接受但仅透传给接受两个位置参数的
``response_fn``。
"""
from __future__ import annotations

import inspect
import re
from typing import Any, Callable, Sequence

from .component import component
from .datatypes import ChatMessage, ChatRole, StreamingChunk, TextContent


def _estimate_usage(messages: list[ChatMessage], reply: ChatMessage) -> dict[str, int]:
    prompt_tokens = sum(len((m.text or "").split()) for m in messages)
    completion_tokens = len((reply.text or "").split())
    return {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens, "total_tokens": prompt_tokens + completion_tokens}


def _normalize_messages(messages: Any) -> list[ChatMessage]:
    out: list[ChatMessage] = []
    for m in messages:
        if isinstance(m, ChatMessage):
            out.append(m)
        elif isinstance(m, str):
            out.append(ChatMessage.from_user(m))
        else:
            raise TypeError(f"Unsupported message type: {type(m)}")
    return out


@component
class MockChatGenerator:
    def __init__(
        self,
        responses: str | ChatMessage | Sequence[str | ChatMessage] | None = None,
        *,
        response_fn: Callable[..., Any] | None = None,
        model: str = "mock-model",
        meta: dict[str, Any] | None = None,
        streaming_callback: Callable[[StreamingChunk], None] | None = None,
        delay: float = 0.0,
    ) -> None:
        if responses is not None and response_fn is not None:
            raise ValueError("Pass either 'responses' or 'response_fn', not both.")
        if delay < 0:
            raise ValueError(f"'delay' must be zero or greater, got {delay}.")
        self._responses = self._normalize_responses(responses)
        self.response_fn = response_fn
        self._response_fn_wants_tools = False
        if response_fn is not None:
            try:
                inspect.signature(response_fn).bind(None, None)
                self._response_fn_wants_tools = True
            except (TypeError, ValueError):
                self._response_fn_wants_tools = False
        self.model = model
        self.meta = meta or {}
        self.streaming_callback = streaming_callback
        self.delay = delay
        self._call_count = 0

    @staticmethod
    def _normalize_responses(responses: Any) -> list[ChatMessage] | None:
        if responses is None:
            return None
        if isinstance(responses, (str, ChatMessage)):
            items = [responses]
        elif isinstance(responses, Sequence):
            items = list(responses)
        else:
            raise TypeError("'responses' must be a string, ChatMessage, or a sequence of them.")
        if len(items) == 0:
            raise ValueError("'responses' must not be an empty list.")
        normalized: list[ChatMessage] = []
        for item in items:
            if isinstance(item, str):
                normalized.append(ChatMessage.from_assistant(item))
            elif isinstance(item, ChatMessage):
                if item.role != ChatRole.ASSISTANT:
                    raise ValueError(f"Each ChatMessage response must have the 'assistant' role, got '{item.role.value}'.")
                normalized.append(item)
            else:
                raise TypeError(f"Each response must be a string or ChatMessage, got {type(item)}.")
        return normalized

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.generators.MockChatGenerator",
            "init_parameters": {
                "responses": [m.to_dict() for m in self._responses] if self._responses is not None else None,
                "model": self.model,
                "meta": self.meta,
                "delay": self.delay,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MockChatGenerator":
        p = dict(data.get("init_parameters", {}))
        if p.get("responses") is not None:
            p["responses"] = [ChatMessage.from_dict(m) for m in p["responses"]]
        return cls(**p)

    def warm_up(self) -> None:
        return None

    @staticmethod
    def _echo_text(messages: list[ChatMessage]) -> str | None:
        for message in reversed(messages):
            if message.text:
                return message.text
        return None

    def _build_meta(self, messages: list[ChatMessage], base: ChatMessage) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "model": self.model,
            "index": 0,
            "finish_reason": "tool_calls" if base.tool_calls else "stop",
            "usage": _estimate_usage(messages, base),
        }
        meta.update(self.meta)
        meta.update(base.meta)
        return meta

    @staticmethod
    def _with_meta(base: ChatMessage, meta: dict[str, Any]) -> ChatMessage:
        return ChatMessage(base._role, list(base._content), meta, base._name)

    def _build_reply(self, messages: list[ChatMessage], tools: Any) -> ChatMessage | None:
        if self.response_fn is not None:
            raw = self.response_fn(messages, tools) if self._response_fn_wants_tools else self.response_fn(messages)
            if isinstance(raw, str):
                base = ChatMessage.from_assistant(raw)
            elif isinstance(raw, ChatMessage):
                if raw.role != ChatRole.ASSISTANT:
                    raise ValueError(f"'response_fn' must return an assistant ChatMessage, got '{raw.role.value}'.")
                base = raw
            else:
                raise TypeError(f"'response_fn' must return a string or ChatMessage, got {type(raw)}.")
            return self._with_meta(base, self._build_meta(messages, base))
        if self._responses is not None:
            base = self._responses[self._call_count % len(self._responses)]
            self._call_count += 1
        else:
            text = self._echo_text(messages)
            if text is None:
                return None
            base = ChatMessage.from_assistant(text)
        return self._with_meta(base, self._build_meta(messages, base))

    def _make_chunks(self, reply: ChatMessage) -> list[StreamingChunk]:
        chunks: list[StreamingChunk] = []
        parts = re.findall(r"\s*\S+\s*|\s+", reply.text) if reply.text else []
        component_info = {"type": type(self).__name__, "name": type(self).__name__}
        for idx, part in enumerate(parts):
            chunks.append(
                StreamingChunk(
                    content=part,
                    meta={**self._build_meta([], reply), "component_info": component_info},
                    index=0,
                    start=(idx == 0),
                )
            )
        if chunks:
            chunks[-1].finish_reason = "tool_calls" if reply.tool_calls else "stop"
        return chunks

    @component.output_types(replies=list[ChatMessage])
    def run(
        self,
        messages: list[ChatMessage],
        streaming_callback: Callable[[StreamingChunk], None] | None = None,
        generation_kwargs: dict[str, Any] | None = None,
        *,
        tools: Any = None,
        tools_strict: bool | None = None,
    ) -> dict[str, Any]:
        messages = _normalize_messages(messages)
        reply = self._build_reply(messages, tools)
        if reply is None:
            return {"replies": []}
        callback = streaming_callback or self.streaming_callback
        if callback:
            for chunk in self._make_chunks(reply):
                callback(chunk)
        return {"replies": [reply]}