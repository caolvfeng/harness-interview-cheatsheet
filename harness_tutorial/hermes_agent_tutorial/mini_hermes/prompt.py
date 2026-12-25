"""mini_hermes.prompt —— Prompt 三层组装、会话冻结快照与缓存断点。

真实源码：agent/system_prompt.py（stable / context / volatile 三层，见文件头注释）、
agent/prompt_builder.py（记忆指引、上下文文件、技能索引）、agent/prompt_caching.py（PromptCachePlan、
Anthropic cache_control 断点）。讲义第 10、11、26 章逐段对照。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PromptTiers:
    """三层：stable（会话期字节稳定）→ context（项目上下文文件）→ volatile（记忆/画像/时间）。"""

    stable: list[str] = field(default_factory=list)
    context: list[str] = field(default_factory=list)
    volatile: list[str] = field(default_factory=list)

    def render_tier(self, name: str, separator: str = "\n\n") -> str:
        return separator.join(p for p in getattr(self, name) if p)

    def render(self, separator: str = "\n\n") -> str:
        return separator.join(p for name in ("stable", "context", "volatile") for p in getattr(self, name) if p)

    def section_names(self) -> dict[str, list[str]]:
        """只给出每层各节的“首行签名”，便于断言层内成员而不被全文淹没。"""
        return {name: [p.splitlines()[0][:48] for p in getattr(self, name)] for name in ("stable", "context", "volatile")}


class PromptBuilder:
    """把各路来源拼成三层。真实工程里由 system_prompt.build_* 在会话开始时调用一次。"""

    @staticmethod
    def build(
        *,
        identity: str = "You are Hermes, a general-purpose agent.",
        soul: str = "",
        tool_guidance: str = "",
        skills_index: str = "",
        context_files: list[tuple[str, str]] | None = None,
        memory_snapshot: str = "",
        user_profile: str = "",
        date_line: str = "",
    ) -> PromptTiers:
        stable: list[str] = [identity]
        if soul:
            stable.append(f"# SOUL.md\n{soul}")
        if tool_guidance:
            stable.append(f"# Tool guidance\n{tool_guidance}")
        if skills_index:
            stable.append(f"# Skills index\n{skills_index}")
        context = [f"# {name}\n{body}" for name, body in (context_files or []) if body]
        volatile: list[str] = []
        if memory_snapshot:
            volatile.append(f"# MEMORY.md\n{memory_snapshot}")
        if user_profile:
            volatile.append(f"# USER.md\n{user_profile}")
        if date_line:
            volatile.append(f"# Date\n{date_line}")
        return PromptTiers(stable=stable, context=context, volatile=volatile)


class FrozenPrompt:
    """一个会话只构建一次 system prompt；记忆以“会话开始时的冻结快照”注入。

    这解释了第 10、12 章的核心矛盾：会话中途改写 MEMORY.md 不会、也不应该改变本轮 prompt，
    只会在下一个会话生效；压缩后的重建必须保持 stable 层字节一致以复用上游前缀缓存。
    """

    def __init__(self, tiers: PromptTiers):
        self.tiers = tiers
        self._text = tiers.render()
        self.build_count = 1

    @classmethod
    def from_sources(cls, *, memory_store=None, **kwargs) -> "FrozenPrompt":
        if memory_store is not None:
            kwargs.setdefault("memory_snapshot", memory_store.render_target("memory"))
            kwargs.setdefault("user_profile", memory_store.render_target("user"))
        return cls(PromptBuilder.build(**kwargs))

    @property
    def text(self) -> str:
        return self._text

    def rebuild_after_compaction(self, memory_store=None) -> "FrozenPrompt":
        """压缩后重建：stable/context 逐字节不变；volatile 重新取快照（真实工程在压缩边界重取）。"""
        tiers = copy.deepcopy(self.tiers)
        if memory_store is not None:
            tiers.volatile = [p for p in tiers.volatile if not p.startswith(("# MEMORY.md", "# USER.md"))]
            mem = memory_store.render_target("memory")
            usr = memory_store.render_target("user")
            if mem:
                tiers.volatile.insert(0, f"# MEMORY.md\n{mem}")
            if usr:
                tiers.volatile.insert(1, f"# USER.md\n{usr}")
        self.tiers = tiers
        self._text = tiers.render()
        self.build_count += 1
        return self


@dataclass
class VolatileLayer:
    """只在本次请求拼接、不写回系统 prompt、也不进会话历史的临时层（预算警告 / 上下文压力）。"""

    notices: list[str] = field(default_factory=list)

    def add(self, text: str) -> "VolatileLayer":
        self.notices.append(text)
        return self

    def applied(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not self.notices:
            return messages
        out = list(messages)
        # 找到最后一条 user 消息并粘贴临时层（不落库）
        for i in range(len(out) - 1, -1, -1):
            if out[i].get("role") == "user":
                row = dict(out[i])
                row["content"] = row.get("content", "") + "\n\n<system-notice>" + " | ".join(self.notices) + "</system-notice>"
                out[i] = row
                break
        return out


@dataclass
class CachePlan:
    """Anthropic 风格缓存断点：stable 尾、context 尾各打一个，最后一条消息打“移动断点”。"""

    ttl: str = "5m"
    marker: dict[str, str] = field(default_factory=lambda: {"type": "ephemeral"})

    def marker_block(self) -> dict[str, Any]:
        return {"type": "ephemeral", "ttl": self.ttl} if self.ttl else {"type": "ephemeral"}

    def mark_system(self, tiers: PromptTiers) -> list[dict[str, Any]]:
        """把三层 system 文本变成带 cache_control 的 blocks；volatile 尾不打（它每次会话才变一次）。"""
        blocks: list[dict[str, Any]] = []
        stable = tiers.render_tier("stable")
        context = tiers.render_tier("context")
        volatile = tiers.render_tier("volatile")
        if stable:
            blocks.append({"type": "text", "text": stable, "cache_control": self.marker_block()})
        if context:
            blocks.append({"type": "text", "text": context, "cache_control": self.marker_block()})
        if volatile:
            blocks.append({"type": "text", "text": volatile})
        return blocks

    def mark_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """在最后一条消息尾部打移动断点（真实工程里断点随对话推进，老断点保留在稳定前缀上）。"""
        out = [dict(m) for m in messages]
        for i in range(len(out) - 1, -1, -1):
            if out[i].get("role") not in ("system",):
                out[i]["cache_control"] = self.marker_block()
                break
        return out