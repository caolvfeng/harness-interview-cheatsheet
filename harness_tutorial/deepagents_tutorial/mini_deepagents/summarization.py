"""上下文摘要压缩与大工具输出卸载，对应讲义第 9、10 章。"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Callable

from .backend import Backend, normalize_path
from .middleware import AgentState, Middleware, ModelRequest
from .types import HumanMessage, Message, ModelResponse, ToolCall, ToolResult

Section = Callable[[list[Message]], str]


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def estimate_message_tokens(message: Message) -> int:
    total = estimate_tokens(message.content)
    for call in message.tool_calls:
        total += estimate_tokens(call.name) + estimate_tokens(json.dumps(call.args, ensure_ascii=False))
    return total


def estimate_messages_tokens(messages: list[Message]) -> int:
    return sum(estimate_message_tokens(message) for message in messages)


def default_summarizer(messages: list[Message]) -> str:
    user_goals = [m.content for m in messages if m.role == "user" and m.content]
    facts = [m.content for m in messages if m.role == "tool" and m.content][:3]
    goal = user_goals[0] if user_goals else "(unknown)"
    lines = [
        "## 目标",
        goal[:200],
        "## 已完成",
        f"- 压缩 {len(messages)} 条旧消息",
    ]
    if facts:
        lines.append("## 关键事实")
        for fact in facts:
            lines.append(f"- {fact[:120]}")
    lines.append("## 下一步")
    lines.append("- 基于最近消息继续当前任务")
    return "\n".join(lines)


class SummarizationMiddleware(Middleware):
    """超过阈值后把旧消息摘要成一条消息，并把完整旧历史写入后端。

    真实 DeepAgents 的摘要会写入 `/conversation_history/{session_id}.md`，
    并用 `_summarization_event` 保留原始消息以供回放；教学版直接替换 messages。
    """

    name = "SummarizationMiddleware"

    def __init__(
        self,
        trigger_tokens: int = 120,
        keep_messages: int = 4,
        session_id: str = "session-1",
        summarizer: Section | None = None,
        backend: Backend | None = None,
    ) -> None:
        self.trigger_tokens = trigger_tokens
        self.keep_messages = keep_messages
        self.session_id = session_id
        self.summarizer = summarizer or default_summarizer
        self.backend = backend
        self.events: list[dict[str, Any]] = []

    def _offload(self, messages: list[Message]) -> str | None:
        if self.backend is None:
            return None
        path = normalize_path(f"/conversation_history/{self.session_id}.md")
        try:
            existing = self.backend.read(path)
        except FileNotFoundError:
            existing = f"# Conversation history {self.session_id}\n"
        blocks = []
        for message in messages:
            header = f"## {message.role}"
            if message.name:
                header += f" ({message.name})"
            blocks.append(header + "\n" + message.content)
        self.backend.write(path, existing + "\n" + "\n\n".join(blocks) + "\n")
        return path

    def before_model(self, state: AgentState) -> dict[str, Any] | None:
        tokens = estimate_messages_tokens(state.messages)
        if tokens < self.trigger_tokens:
            return None
        keep = max(1, self.keep_messages)
        if len(state.messages) <= keep + 1:
            return None
        old = state.messages[:-keep]
        recent = state.messages[-keep:]
        summary = self.summarizer(old)
        path = self._offload(old)
        if path:
            summary = f"{summary}\n\n完整历史已写入 {path}，需要时可用 read_file 读回。"
        state.messages = [HumanMessage(content=f"[上下文摘要]\n{summary}"), *recent]
        self.events.append({"tokens_before": tokens, "summarized": len(old), "path": path})
        state.trace.append({"event": "summarize", "summarized": len(old), "path": path})
        return None


class ToolOutputSlimMiddleware(Middleware):
    """大工具输出落盘为 artifact，模型只看到头尾预览。"""

    name = "ToolOutputSlimMiddleware"

    def __init__(self, backend: Backend, max_chars: int = 300, preview_chars: int = 120) -> None:
        self.backend = backend
        self.max_chars = max_chars
        self.preview_chars = preview_chars
        self.offloaded_paths: list[str] = []

    def wrap_tool_call(self, state: AgentState, call: ToolCall, handler: Callable[[ToolCall], ToolResult]) -> ToolResult:
        result = handler(call)
        if result.is_error or len(result.content) <= self.max_chars:
            return result
        digest = hashlib.sha256(result.content.encode("utf-8")).hexdigest()[:12]
        path = normalize_path(f"/artifacts/{call.name}-{digest}.txt")
        self.backend.write(path, result.content)
        self.offloaded_paths.append(path)
        head = result.content[: self.preview_chars]
        tail = result.content[-self.preview_chars :]
        stub = (
            f"[output offloaded] {len(result.content)} chars -> {path}\n"
            f"--- head ---\n{head}\n... ({len(result.content) - 2 * self.preview_chars} chars omitted) ...\n--- tail ---\n{tail}"
        )
        return ToolResult(content=stub, metadata={**result.metadata, "offloaded_to": path})