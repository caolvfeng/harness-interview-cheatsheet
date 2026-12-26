# -*- coding: utf-8 -*-
"""mini_ragflow.llm —— LLM 适配层与脚本化模型。

真实侧模型适配在 `internal/service` 模型驱动（OpenAI 兼容 / 各厂商驱动），流式走 SSE；
mini 的 ``ScriptedModel`` 按规则表返回确定性回复，便于离线复现对话与生成评测。
"""
import re
from abc import ABC, abstractmethod
from typing import Any, Iterator, Optional, Sequence

from .embedding import hash_embed
from .errors import ValidationError

_VAR_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")

PROMPT_TEMPLATES: dict[str, str] = {
    "qa_ragflow": (
        "你是 RAGFlow 问答助手。仅依据下面「已知内容」回答，不得编造；"
        "引用依据时按命中序号在答案中标注 [ID:0]、[ID:1] …。\n\n"
        "已知内容:\n{context}\n\n"
        "问题:\n{question}"
    ),
}


def render_prompt(template: str, **kwargs: Any) -> str:
    """``{var}`` 单花括号替换；缺键抛 ``ValidationError``。"""

    def repl(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in kwargs:
            raise ValidationError(f"missing prompt variable: {name}")
        return str(kwargs[name])

    return _VAR_RE.sub(repl, template)


class LLMAdapter(ABC):
    """模型适配接口：同步 chat 与流式 stream。"""

    @abstractmethod
    def chat(self, messages: list[dict]) -> str:
        """返回完整回复文本。"""

    def stream(self, messages: list[dict], chunk_size: int = 8) -> Iterator[str]:
        """默认实现：把 chat 结果按 ``chunk_size`` 字符切片产出。"""
        text = self.chat(messages)
        for i in range(0, len(text), chunk_size):
            yield text[i:i + chunk_size]


class ScriptedModel(LLMAdapter):
    """规则脚本化模型：消息中命中规则 key 即返回对应回复，按顺序先命中先用。

    Attributes:
        rules: ``[(key, reply), ...]`` 规则表。
        default: 全部未命中时的兜底回复。
        calls: chat/stream 累计调用次数。
        seen: 每轮最后一条 user 消息内容列表。
    """

    def __init__(
        self,
        rules: Optional[Sequence[tuple[str, str]]] = None,
        default: str = "。",
    ) -> None:
        self.rules: list[tuple[str, str]] = list(rules or [])
        self.default = default
        self.calls = 0
        self.seen: list[str] = []

    @staticmethod
    def _last_user(messages: list[dict]) -> str:
        for msg in reversed(messages):
            if msg.get("role") == "user":
                return str(msg.get("content", ""))
        return ""

    def chat(self, messages: list[dict]) -> str:
        self.calls += 1
        last = self._last_user(messages)
        self.seen.append(last)
        for key, reply in self.rules:
            if key and key in last:
                return reply
        return self.default

    def stream(self, messages: list[dict], chunk_size: int = 8) -> Iterator[str]:
        self.calls += 1
        last = self._last_user(messages)
        self.seen.append(last)
        reply = self.default
        for key, candidate in self.rules:
            if key and key in last:
                reply = candidate
                break
        for i in range(0, len(reply), chunk_size):
            yield reply[i:i + chunk_size]

    def embed(self, text: str) -> list[float]:
        """确定性哈希向量占位（真实侧为 embedding 模型）。"""
        return hash_embed(text)
