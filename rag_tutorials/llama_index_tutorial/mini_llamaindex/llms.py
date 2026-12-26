"""组成 3 · 离线 LLM 抽象与脚本化实现（不含任何网络/模型调用）。

对应真实源码：
- ``llama-index-core/llama_index/core/base/llms/types.py``（``ChatMessage`` /
  ``CompletionResponse`` / ``ChatResponse``）；
- ``llama-index-core/llama_index/core/llms/llm.py``（``LLM`` 抽象基类）；
- ``llama-index-core/llama_index/core/llms/custom.py``（``CustomLLM`` 子类轨道）；
- ``llama-index-core/llama_index/core/llms/mock.py``（``MockLLM``）。

mini 版说明：
- 真实 ``LLM`` 抽象带 ``metadata`` / 回调管理 / 流式与异步轨道；本模块只保留
  ``complete`` / ``chat`` 两条同步轨道与 ``calls`` 观测口径。
- 真实 ``CustomLLM`` 把 messages 经 ``messages_to_prompt`` 包装后再交给子类；
  本模块按 mini 契约，chat 轨道直接拼成 ``"<role>: <content>"`` 逐行文本。
- tokenize 规则与 ``demos/_support.py`` 的哈希袋词向量 token 规则完全一致，
  保证两条轨道 token 计数可比对。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .observability import get_dispatcher

# 与 demos/_support.py 的 _TOKEN 同一正则：英文/数字/下划线成词，中文单字成词。
_TOKEN = re.compile(r"[a-z0-9_]+|[一-鿿]")


def tokenize(text: str) -> list[str]:
    """把文本切成 token 列表（小写化后匹配；连续空白自然成为分隔）。"""
    return _TOKEN.findall(text.lower())


def count_tokens(text: str) -> int:
    """token 个数（真实：``LLM.token_count`` 的口径，mini 直接用 token 列表长度）。"""
    return len(tokenize(text))


@dataclass
class ChatMessage:
    """一条对话消息（真实：``base/llms/types.py`` 同名 dataclass）。"""

    role: str  # "system" | "user" | "assistant" | "tool"
    content: str


@dataclass
class CompletionResponse:
    """补全响应（真实：同名 dataclass，另有 delta / raw 等字段，mini 不收录）。"""

    text: str


@dataclass
class ChatResponse:
    """对话响应（真实：同名 dataclass，另有 delta / raw 等字段，mini 不收录）。"""

    message: ChatMessage


class LLM:
    """LLM 抽象基类（真实：``llms/llm.py`` 同名类）。"""

    def complete(self, prompt: str) -> CompletionResponse:
        raise NotImplementedError

    def chat(self, messages: list[ChatMessage]) -> ChatResponse:
        raise NotImplementedError


class ScriptedLLM(LLM):
    """按脚本回话的离线 LLM：``handler(prompt) -> 回复文本``（真实：``CustomLLM`` 子类轨道）。

    两条轨道都把送给模型的 prompt 录制进 ``calls``，供教学观察「prompt 是怎么拼出来的」。
    """

    def __init__(self, handler: Callable[[str], str], *, name: str = "scripted-offline") -> None:
        self._handler = handler
        self.name = name
        self._calls: list[str] = []

    @property
    def calls(self) -> list[str]:
        """只读副本：每次送给 handler 的 prompt 列表。"""
        return list(self._calls)

    @property
    def n_calls(self) -> int:
        return len(self._calls)

    def complete(self, prompt: str) -> CompletionResponse:
        """补全轨道：以 prompt 调 handler，并用 ``llm.complete`` span 埋点。"""
        with get_dispatcher().ctx("llm.complete", f"{type(self).__name__}.complete",
                                  prompt_tokens=count_tokens(prompt)):
            self._calls.append(prompt)
            return CompletionResponse(text=self._handler(prompt))

    def chat(self, messages: list[ChatMessage]) -> ChatResponse:
        """对话轨道：先把消息拼成 ``"<role>: <content>"`` 逐行文本，再调 handler。"""
        prompt = "\n".join(f"{m.role}: {m.content}" for m in messages)
        with get_dispatcher().ctx("llm.chat", f"{type(self).__name__}.chat",
                                  n_messages=len(messages),
                                  prompt_tokens=count_tokens(prompt)):
            self._calls.append(prompt)
            return ChatResponse(
                message=ChatMessage(role="assistant", content=self._handler(prompt))
            )


class MockLLM(ScriptedLLM):
    """固定返回 ``"text text ..."`` 的离线占位 LLM（真实：``llms/mock.py`` 同名类）。

    真实 ``MockLLM`` 在未指定 ``max_tokens`` 时回显 prompt；mini 按契约固定返回
    8 个 ``text``，模仿真实 MockLLM 的重复占位输出。
    """

    def __init__(self, *_args, **_kwargs) -> None:  # noqa: D401 - 契约不接收 handler
        super().__init__(lambda _prompt: " ".join(["text"] * 8), name="mock-offline")
