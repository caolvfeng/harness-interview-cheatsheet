"""memory.py —— RAG 组成 10（对话与记忆 Chat & Memory）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/memory/chat_memory_buffer.py            —— ChatMemoryBuffer
- llama_index/core/memory/summary_memory_buffer.py          —— ChatSummaryMemoryBuffer
- llama_index/core/memory/composable_memory.py             —— SimpleComposableMemory
- llama_index/core/memory/chat_store/simple_chat_store.py  —— SimpleChatStore

mini 版简化：
- 真实记忆缓冲区的 token 计数挂钩 LLM metadata（context_window / num_output），
  mini 版统一用 ``count_tokens`` 数词元，超出预算即按时间序从旧到新丢弃；
- 真实 SummaryMemoryBuffer 会缓存已摘要消息并可落盘到 chat_store；mini 版摘要结果
  只在本轮 ``get()`` 内有效，不持久化、不缓存历史摘要；
- 真实 ChatStore 有 SQL / Redis 等后端，mini 版只保留进程内 dict 的 SimpleChatStore；
- 真实 ChatMemoryBuffer 在单条消息超预算时抛 ValueError，mini 版把该消息内容截断到
  预算内（见 ``_truncate_content``）。
"""
from __future__ import annotations

from typing import Any, Optional

from .llms import ChatMessage, count_tokens, tokenize
from .prompts import CHAT_SUMMARY_TEMPLATE


# ───────────────────────────── 基础工具 ─────────────────────────────


def _truncate_content(content: str, budget: int) -> str:
    """把内容截断到 ``budget`` 个词元以内（mini 版简化：真实行为是抛错）。"""
    if budget <= 0:
        return ""
    toks = tokenize(content)
    if len(toks) <= budget:
        return content
    kept = toks[:budget]
    # 中文词元是单字，直接拼接；英文词元用空格连接，避免把单词压成碎片。
    if all(len(t) == 1 and "\u4e00" <= t <= "\u9fff" for t in kept):
        return "".join(kept)
    return " ".join(kept)


def _content_tokens(message: ChatMessage) -> int:
    return count_tokens(message.content)


# ───────────────────────────── 消息缓冲 ─────────────────────────────


class ChatMemoryBuffer:
    """按 token 预算保留最近对话的内存记忆缓冲。

    真实对应：``llama_index.core.memory.chat_memory_buffer.ChatMemoryBuffer``。

    Args:
        token_limit: 本轮记忆允许占用的词元上限。
        chat_history: 初始对话消息列表（``ChatMessage``）。
    """

    def __init__(self, token_limit: int = 3000, chat_history: Optional[list[ChatMessage]] = None) -> None:
        self.token_limit = token_limit
        self._messages: list[ChatMessage] = list(chat_history or [])
        self._last_truncated = 0

    # ── 写入 ──────────────────────────────────────────────────────

    def put(self, message: ChatMessage) -> None:
        """追加一条消息。"""
        self._messages.append(message)

    def put_messages(self, messages: list[ChatMessage]) -> None:
        """批量追加消息。"""
        self._messages.extend(messages)

    # ── 读取 ──────────────────────────────────────────────────────

    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """从最新一条往回取，直到占用词元超过 ``token_limit - initial_token_count``。

        返回结果保持原始时间顺序；``last_truncated`` 记录本次被丢弃的旧消息条数。
        """
        budget = self.token_limit - initial_token_count
        kept_rev: list[ChatMessage] = []
        used = 0
        dropped = 0
        for message in reversed(self._messages):
            tokens = _content_tokens(message)
            if used + tokens <= budget:
                kept_rev.append(message)
                used += tokens
            elif not kept_rev and tokens > budget:
                # 最新一条就超预算：保留它，但把内容截断到能装下（mini 版简化）。
                kept_rev.append(
                    ChatMessage(role=message.role, content=_truncate_content(message.content, budget))
                )
            else:
                dropped += 1
        self._last_truncated = dropped
        return list(reversed(kept_rev))

    def get_all(self) -> list[ChatMessage]:
        """返回全部历史消息（副本）。"""
        return list(self._messages)

    # ── 维护 ──────────────────────────────────────────────────────

    def set(self, messages: list[ChatMessage]) -> None:
        """整体替换历史消息。"""
        self._messages = list(messages)

    def reset(self) -> None:
        """清空记忆。"""
        self._messages = []
        self._last_truncated = 0

    @property
    def last_truncated(self) -> int:
        """最近一次 ``get()`` 丢掉的消息条数。"""
        return self._last_truncated

    def to_dict(self) -> dict[str, Any]:
        """序列化为可 JSON 化的字典。"""
        return {
            "token_limit": self.token_limit,
            "messages": [{"role": m.role, "content": m.content} for m in self._messages],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatMemoryBuffer":
        """从 ``to_dict()`` 的字典重建缓冲。"""
        messages = [ChatMessage(role=m["role"], content=m["content"]) for m in data.get("messages", [])]
        return cls(token_limit=data.get("token_limit", 3000), chat_history=messages)


class ChatSummaryMemoryBuffer(ChatMemoryBuffer):
    """超限时把最旧的一批消息摘要成一条 system 消息的记忆缓冲。

    真实对应：``llama_index.core.memory.summary_memory_buffer.ChatSummaryMemoryBuffer``。
    """

    def __init__(self, llm: Any, token_limit: int = 600, chat_history: Optional[list[ChatMessage]] = None,
                 **kwargs: Any) -> None:
        super().__init__(token_limit=token_limit, chat_history=chat_history)
        self._llm = llm
        self.last_summarized: list[ChatMessage] = []
        self.included_summary: bool = False

    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """超预算时摘要最旧消息，返回 [摘要消息] + 最新若干条消息。"""
        budget = self.token_limit - initial_token_count
        kept_rev: list[ChatMessage] = []
        used = 0
        dropped_rev: list[ChatMessage] = []
        for message in reversed(self._messages):
            tokens = _content_tokens(message)
            if used + tokens <= budget:
                kept_rev.append(message)
                used += tokens
            else:
                dropped_rev.append(message)

        kept = list(reversed(kept_rev))
        summarized_old = list(reversed(dropped_rev))

        if not summarized_old:
            self.last_summarized = []
            self.included_summary = False
            return kept

        # 用摘要模板把最旧的一批消息压成一条 system 消息。
        chat_history_text = "\n".join(f"{m.role}: {m.content}" for m in summarized_old)
        prompt = CHAT_SUMMARY_TEMPLATE.format(chat_history=chat_history_text)
        summary_text = self._llm.complete(prompt).text.strip()
        summary_message = ChatMessage(role="system", content=f"Summary: {summary_text}")

        # 摘要消息自身也占 token：从最旧的保留消息起回退，直到摘要 + 保留消息装得下预算。
        summary_tokens = _content_tokens(summary_message)
        while kept and summary_tokens + used > budget:
            oldest = kept.pop(0)
            used -= _content_tokens(oldest)

        self.last_summarized = summarized_old
        self.included_summary = True
        return [summary_message] + kept


# ───────────────────────────── 可组合记忆 ─────────────────────────────


class SimpleComposableMemory:
    """主记忆 + 若干次要记忆源的组合记忆。

    真实对应：``llama_index.core.memory.composable_memory.SimpleComposableMemory``。
    读取时次要记忆源排在前，主记忆排在后。
    """

    def __init__(self, primary_memory: ChatMemoryBuffer,
                 secondary_memory_sources: Optional[list[ChatMemoryBuffer]] = None) -> None:
        self.primary_memory = primary_memory
        self.secondary_memory_sources = list(secondary_memory_sources or [])

    def put(self, message: ChatMessage) -> None:
        """写入主记忆。"""
        self.primary_memory.put(message)

    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """拼接全部次要记忆消息（在前）+ 主记忆消息（在后）。"""
        messages: list[ChatMessage] = []
        for source in self.secondary_memory_sources:
            messages.extend(source.get(initial_token_count))
        messages.extend(self.primary_memory.get(initial_token_count))
        return messages


# ───────────────────────────── 对话存储 ─────────────────────────────


class SimpleChatStore:
    """进程内 dict 实现的对话存储（真实侧另有 SQL/Redis 后端）。"""

    def __init__(self) -> None:
        self._data: dict[str, list[ChatMessage]] = {}

    def add_message(self, key: str, message: ChatMessage) -> None:
        """向某个会话追加一条消息。"""
        self._data.setdefault(key, []).append(message)

    def get_messages(self, key: str) -> list[ChatMessage]:
        """返回某个会话的全部消息（副本）。"""
        return list(self._data.get(key, []))

    def delete_messages(self, key: str) -> None:
        """删除某个会话。"""
        self._data.pop(key, None)
