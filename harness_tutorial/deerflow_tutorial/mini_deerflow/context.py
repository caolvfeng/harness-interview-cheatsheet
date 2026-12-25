"""上下文工程：token 预算、摘要压缩与工具输出裁剪。

对应真实 DeerFlow 的 runtime/context_compaction.py 与
agents/middlewares/{summarization,token_budget,tool_output_budget}_middleware.py。
离线版保证确定性：同样的输入总是产出同样的摘要文本与统计。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from .messages import AIMessage, BaseMessage, SystemMessage, ToolMessage, estimate_tokens, total_tokens


@dataclass
class ContextBudget:
    max_tokens: int = 900
    keep_last: int = 4
    summary_max_chars: int = 220
    tool_output_max_chars: int = 600

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_tokens": self.max_tokens,
            "keep_last": self.keep_last,
            "summary_max_chars": self.summary_max_chars,
            "tool_output_max_chars": self.tool_output_max_chars,
        }


@dataclass
class CompactionReport:
    before_tokens: int
    after_tokens: int
    dropped_messages: int
    kept_messages: int
    summarized: bool
    summary: str = ""
    dropped_roles: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "before_tokens": self.before_tokens,
            "after_tokens": self.after_tokens,
            "dropped_messages": self.dropped_messages,
            "kept_messages": self.kept_messages,
            "summarized": self.summarized,
            "summary": self.summary,
            "dropped_roles": list(self.dropped_roles),
        }


def truncate_tool_output(text: str, max_chars: int) -> tuple[str, dict[str, Any]]:
    """头尾保留 + 中间省略；返回裁剪后的文本与统计，避免模型只看到开头而丢掉结尾错误信息。"""
    if max_chars <= 0 or len(text) <= max_chars:
        return text, {"truncated": False, "original_chars": len(text), "kept_chars": len(text)}
    head = max_chars // 2
    tail = max_chars - head
    marker = f"\n...[truncated {len(text) - head - tail} chars]...\n"
    clipped = text[:head] + marker + text[-tail:]
    return clipped, {
        "truncated": True,
        "original_chars": len(text),
        "kept_chars": len(clipped),
        "omitted_chars": len(text) - head - tail,
    }


def _snippet(text: str, limit: int) -> str:
    single = " ".join(text.split())
    return single if len(single) <= limit else single[: limit - 1] + "…"


def _summarize(messages: list[BaseMessage], max_chars: int) -> str:
    lines: list[str] = []
    for msg in messages:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            calls = ", ".join(f"{c.name}({c.id})" for c in msg.tool_calls)
            lines.append(f"- assistant 调用工具：{calls}")
        elif isinstance(msg, ToolMessage):
            state = "错误" if msg.is_error else "结果"
            lines.append(f"- 工具{state} {msg.tool_call_id}：{_snippet(msg.content, 48)}")
        else:
            lines.append(f"- {msg.role}：{_snippet(msg.content, 64)}")
    text = "历史对话摘要（较早消息已压缩，原始内容不在上下文中；需要时请重新查询）：\n" + "\n".join(lines)
    if len(text) > max_chars:
        text = text[: max_chars - 1] + "…"
    return text


def _safe_split_index(messages: list[BaseMessage], keep_last: int) -> int:
    """确定保留区起点，且不拆散 ToolMessage 与其配对的 AIMessage(tool_calls)。

    从尾部向前收缩边界：只要保留区里的某个 ToolMessage 找不到仍在保留区内的
    配对 AIMessage，就把边界再向前挪一条，直到所有保留的 ToolMessage 都有配对
    （最坏情况退化为保留全部消息）。
    """
    if len(messages) <= keep_last:
        return 0
    idx = max(0, len(messages) - keep_last)
    while idx > 0:
        kept = messages[idx:]
        needed = {m.tool_call_id for m in kept if isinstance(m, ToolMessage)}
        have = {c.id for m in kept if isinstance(m, AIMessage) for c in m.tool_calls}
        if not (needed - have):
            break
        idx -= 1
    return idx


class ContextCompactor:
    def __init__(self, budget: ContextBudget | None = None) -> None:
        self.budget = budget or ContextBudget()
        self.history: list[dict[str, Any]] = []

    def compact(self, messages: list[BaseMessage]) -> tuple[list[BaseMessage], CompactionReport]:
        before = total_tokens(messages)
        if before <= self.budget.max_tokens:
            report = CompactionReport(
                before_tokens=before,
                after_tokens=before,
                dropped_messages=0,
                kept_messages=len(messages),
                summarized=False,
            )
            self.history.append({"before": before, "after": before, "summarized": False})
            return list(messages), report

        system_msgs = [m for m in messages if isinstance(m, SystemMessage)]
        convo = [m for m in messages if not isinstance(m, SystemMessage)]
        split = _safe_split_index(convo, self.budget.keep_last)
        if split == 0 and len(convo) > 1:
            # keep_last 覆盖了全部消息但预算仍超：逐步缩小保留窗口，找可安全切分的边界
            for keep in range(min(len(convo) - 1, self.budget.keep_last - 1), 0, -1):
                candidate = _safe_split_index(convo, keep)
                if candidate > 0:
                    split = candidate
                    break
        older, recent = convo[:split], convo[split:]
        if not older:
            # 无法在不拆散工具调用对的前提下切分（如全部消息同属一个工具组）：
            # 原样保留并标记未压缩，避免产生孤儿 ToolMessage。
            report = CompactionReport(
                before_tokens=before,
                after_tokens=before,
                dropped_messages=0,
                kept_messages=len(messages),
                summarized=False,
            )
            self.history.append({"before": before, "after": before, "summarized": False})
            return list(messages), report
        summary_text = _summarize(older, self.budget.summary_max_chars)
        summary_msg = SystemMessage(
            content=summary_text,
            id=f"summary-{len(older)}-{before}",
            metadata={"kind": "compaction_summary", "dropped_messages": len(older)},
        )
        new_messages = [*system_msgs, summary_msg, *copy.deepcopy(recent)]
        after = total_tokens(new_messages)
        report = CompactionReport(
            before_tokens=before,
            after_tokens=after,
            dropped_messages=len(older),
            kept_messages=len(recent),
            summarized=True,
            summary=summary_text,
            dropped_roles=[m.role for m in older],
        )
        self.history.append({"before": before, "after": after, "summarized": True, "dropped": len(older)})
        return new_messages, report

    def clip_tool_message(self, message: ToolMessage) -> tuple[ToolMessage, dict[str, Any]]:
        clipped, info = truncate_tool_output(message.content, self.budget.tool_output_max_chars)
        updated = copy.deepcopy(message)
        updated.content = clipped
        if info["truncated"]:
            updated.metadata.update({"truncated": True, "original_chars": info["original_chars"]})
        return updated, info