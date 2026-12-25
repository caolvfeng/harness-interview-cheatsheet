"""mini_hermes.compaction —— 上下文压缩：50% 预检、85% 卫生压缩、成对不拆与父子会话血缘。

真实源码：agent/context_compressor.py（4931 行）、agent/turn_context_compaction.py、
agent/context_engine/contract.py（ContextEngine ABC 的 should_compress_preflight / compress）。
讲义第 11 章逐段讲。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from . import message as M

SUMMARY_PROMPT = (
    "把下面这段较早的对话压缩成不超过 8 行的要点摘要：保留用户目标、已确认事实、关键数字与出处、"
    "尚未完成的事项、动过的文件或工具结果；不要编造未出现的信息。"
)


@dataclass
class CompactionResult:
    happened: bool
    reason: str                     # preflight | hygiene | skipped
    messages: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    dropped: int = 0
    kept: int = 0
    strategy: str = "none"          # llm | fallback | none
    child_session_id: str | None = None
    parent_session_id: str | None = None
    boundary: int = 0               # 切点在原消息列表中的下标
    memory_flushed: bool = False


def default_summarizer(messages: list[dict[str, Any]]) -> str:
    """确定性摘要器：把被丢弃的消息按角色压成要点（真实工程用辅助模型生成，失败有回退）。"""
    lines = []
    for m in messages:
        text = M.content_text(m).strip().replace("\n", " ")
        if m["role"] == "user" and text:
            lines.append(f"- 用户：{text[:60]}")
        elif m["role"] == "assistant" and text:
            lines.append(f"- 助手：{text[:60]}")
        elif m["role"] == "assistant" and m.get("tool_calls"):
            names = ",".join(tc["function"]["name"] for tc in m["tool_calls"])
            lines.append(f"- 调用工具：{names}")
        elif m["role"] == "tool":
            lines.append(f"- 工具结果({m.get('name', '?')})：{text[:50]}")
    return "\n".join(lines[:16]) + (f"\n…（共 {len(lines)} 条要点）" if len(lines) > 16 else "")


class ContextCompressor:
    def __init__(
        self,
        *,
        context_window: int = 8000,
        preflight_ratio: float = 0.50,
        hygiene_ratio: float = 0.85,
        keep_last: int = 20,
        summarizer: Callable[[list[dict[str, Any]]], str] | None = None,
        fallback_summarizer: Callable[[list[dict[str, Any]]], str] | None = None,
    ):
        self.context_window = context_window
        self.preflight_ratio = preflight_ratio
        self.hygiene_ratio = hygiene_ratio
        self.keep_last = keep_last
        self.summarizer = summarizer or default_summarizer
        self.fallback_summarizer = fallback_summarizer
        self.history: list[dict[str, Any]] = []  # 每次压缩的账本

    # ── 压力判断 ─────────────────────────────────────────────────────────
    def pressure(self, messages: list[dict[str, Any]]) -> float:
        return M.estimate_tokens(messages) / float(self.context_window)

    def should_compress_preflight(self, messages: list[dict[str, Any]]) -> bool:
        return self.pressure(messages) >= self.preflight_ratio

    def should_compress_hygiene(self, messages: list[dict[str, Any]]) -> bool:
        return self.pressure(messages) >= self.hygiene_ratio

    # ── 切点：保留最后 N 条，但绝不切开 tool_calls / tool 结果对 ───────────
    def choose_boundary(self, messages: list[dict[str, Any]]) -> int:
        body = [m for m in messages if m["role"] != "system"]
        if len(body) <= self.keep_last:
            return len(messages)
        cut_in_body = len(body) - self.keep_last
        # 把 body 下标换算成 messages 下标（system 只可能在最前）
        offset = len(messages) - len(body)
        cut = cut_in_body + offset
        for start, end in M.tool_pairs(messages):
            if start < cut <= end:
                cut = start  # 整对划入“保留”一侧
                break
        # 若切点落在 tool 消息上（说明前一对跨界），继续前移到该对起点
        while cut > 0 and cut < len(messages) and messages[cut]["role"] == "tool":
            cut -= 1
        return cut

    # ── 压缩 ─────────────────────────────────────────────────────────────
    def compress(
        self,
        messages: list[dict[str, Any]],
        *,
        reason: str = "preflight",
        session_id: str | None = None,
        session_store: Any = None,
        on_pre_compress: Callable[[list[dict[str, Any]]], None] | None = None,
    ) -> CompactionResult:
        fired = self.should_compress_hygiene(messages) if reason == "hygiene" else self.should_compress_preflight(messages)
        if not fired:
            return CompactionResult(happened=False, reason="skipped", messages=list(messages), strategy="none")

        flushed = False
        if on_pre_compress is not None:      # 压缩前先把记忆刷盘（真实工程 on_pre_compress checkpoint）
            on_pre_compress(messages)
            flushed = True

        cut = self.choose_boundary(messages)
        if cut >= len(messages) or cut <= 0:
            return CompactionResult(happened=False, reason="skipped", messages=list(messages), strategy="none", memory_flushed=flushed)

        dropped = [m for m in messages[:cut] if m["role"] != "system"]
        tail = list(messages[cut:])
        system_msgs = [m for m in messages[:cut] if m["role"] == "system"]

        strategy = "llm"
        try:
            summary = self.summarizer(dropped)
            if not summary.strip():
                raise ValueError("空摘要")
        except Exception:
            if self.fallback_summarizer is not None:
                summary = self.fallback_summarizer(dropped)
                strategy = "fallback"
            else:
                summary = default_summarizer(dropped)
                strategy = "fallback"

        summary_text = f"[上下文摘要 · 早前 {len(dropped)} 条消息已折叠]\n{summary}"
        # 摘要与保留下来的第一条 user 合并，避免出现连续两条 user（严格交替规则 R5）
        if tail and tail[0]["role"] == "user":
            first = dict(tail[0])
            first["content"] = summary_text + "\n\n" + M.content_text(tail[0])
            tail = [first] + tail[1:]
        else:
            tail = [M.user(summary_text)] + tail

        new_messages = system_msgs + tail
        child_id = None
        if session_store is not None and session_id:
            child_id = session_store.create_child_session(session_id, summary_text)

        result = CompactionResult(
            happened=True, reason=reason, messages=new_messages, summary=summary_text,
            dropped=len(dropped), kept=len(tail), strategy=strategy,
            child_session_id=child_id, parent_session_id=session_id, boundary=cut, memory_flushed=flushed,
        )
        self.history.append({"reason": reason, "dropped": len(dropped), "kept": len(tail), "strategy": strategy,
                             "pressure_before": round(self.pressure(messages), 3)})
        return result