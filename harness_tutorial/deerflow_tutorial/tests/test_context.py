"""上下文工程：预算压缩、配对保留、工具输出裁剪与报告字段。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.context import (  # noqa: E402
    ContextBudget,
    ContextCompactor,
    truncate_tool_output,
)
from mini_deerflow.messages import (  # noqa: E402
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
)


def _long_human(n: int, token_ish: str = "context sentence") -> HumanMessage:
    return HumanMessage(content=" ".join([token_ish] * n))


class TestCompaction(unittest.TestCase):
    def _compactor(self, max_tokens=40, keep_last=2):
        return ContextCompactor(ContextBudget(max_tokens=max_tokens, keep_last=keep_last))

    def test_under_budget_unchanged(self):
        messages = [SystemMessage(content="sys"), HumanMessage(content="hi")]
        compactor = self._compactor(max_tokens=900)
        result, report = compactor.compact(messages)
        self.assertEqual(len(result), 2)
        self.assertFalse(report.summarized)
        self.assertEqual(report.dropped_messages, 0)
        self.assertEqual(report.before_tokens, report.after_tokens)

    def test_over_budget_summarizes_and_retains_system(self):
        messages = [SystemMessage(content="base system rules")]
        for i in range(6):
            messages.append(_long_human(6, f"topic-{i} detail"))
            messages.append(AIMessage(content=f"answer {i}"))
        compactor = self._compactor(max_tokens=30)
        result, report = compactor.compact(messages)
        self.assertTrue(report.summarized)
        self.assertLess(report.after_tokens, report.before_tokens)
        self.assertGreater(report.dropped_messages, 0)
        self.assertEqual(report.dropped_roles[0], "human")

        roles = [m.role for m in result]
        self.assertIn("system", roles)
        self.assertEqual(result[0].content, "base system rules")
        summary = next(m for m in result if m.metadata.get("kind") == "compaction_summary")
        self.assertIn("历史对话摘要", summary.content)

    def test_keeps_tool_message_paired_with_ai_message(self):
        messages = [
            SystemMessage(content="sys"),
            HumanMessage(content="old1"),
            HumanMessage(content="old2"),
            AIMessage(
                content="call",
                tool_calls=[ToolCall(id="c1", name="echo", args={"text": "1"})],
            ),
            ToolMessage(content="result", tool_call_id="c1"),
            HumanMessage(content="final question"),
        ]
        compactor = self._compactor(max_tokens=20, keep_last=3)
        result, report = compactor.compact(messages)
        kept_ai = [m for m in result if isinstance(m, AIMessage)]
        kept_tool = [m for m in result if isinstance(m, ToolMessage)]
        kept_call_ids = {c.id for m in kept_ai for c in m.tool_calls}
        for tool_msg in kept_tool:
            self.assertIn(tool_msg.tool_call_id, kept_call_ids)
        self.assertTrue(report.kept_messages >= 1)

    def test_keeps_paired_ai_when_other_roles_interleave(self):
        # A H T 序列：边界若只保留 H、T 会丢掉配对的 AIMessage，应一路回退到 A。
        messages = [
            SystemMessage(content="sys"),
            AIMessage(
                content="call",
                tool_calls=[ToolCall(id="c1", name="echo", args={"text": "1"})],
            ),
            HumanMessage(content="interleaved"),
            ToolMessage(content="result", tool_call_id="c1"),
        ]
        compactor = self._compactor(max_tokens=20, keep_last=2)
        result, report = compactor.compact(messages)
        kept_ai = [m for m in result if isinstance(m, AIMessage)]
        kept_tool = [m for m in result if isinstance(m, ToolMessage)]
        kept_call_ids = {c.id for m in kept_ai for c in m.tool_calls}
        self.assertEqual(len(kept_tool), 1)
        self.assertIn(kept_tool[0].tool_call_id, kept_call_ids)
        # 无法在不拆散工具组的前提下切分时，安全退化：不压缩、原样保留。
        self.assertFalse(report.summarized)
        self.assertEqual(report.dropped_messages, 0)

    def test_report_fields_complete(self):
        messages = [SystemMessage(content="s"), _long_human(8)]
        _, report = self._compactor(max_tokens=20).compact(messages)
        for field_name in (
            "before_tokens",
            "after_tokens",
            "dropped_messages",
            "kept_messages",
            "summarized",
            "summary",
            "dropped_roles",
        ):
            self.assertTrue(hasattr(report, field_name), f"缺少字段 {field_name}")
        payload = report.to_dict()
        self.assertIn("dropped_roles", payload)


class TestToolOutputTruncation(unittest.TestCase):
    def test_short_text_unchanged(self):
        text = "short"
        clipped, info = truncate_tool_output(text, max_chars=100)
        self.assertEqual(clipped, text)
        self.assertFalse(info["truncated"])

    def test_long_text_keeps_head_and_tail(self):
        text = "x" * 100
        clipped, info = truncate_tool_output(text, max_chars=40)
        self.assertTrue(info["truncated"])
        self.assertEqual(info["original_chars"], 100)
        self.assertIn("truncated", clipped)
        self.assertTrue(clipped.startswith("x" * 20))
        self.assertTrue(clipped.endswith("x" * 20))
        self.assertEqual(info["omitted_chars"], 60)

    def test_clip_tool_message_updates_content_and_metadata(self):
        compactor = ContextCompactor(ContextBudget(tool_output_max_chars=30))
        tool_msg = ToolMessage(content="y" * 80, tool_call_id="c1")
        clipped, info = compactor.clip_tool_message(tool_msg)
        self.assertTrue(info["truncated"])
        self.assertNotEqual(clipped.content, tool_msg.content)
        self.assertTrue(clipped.metadata["truncated"])
        self.assertEqual(clipped.metadata["original_chars"], 80)
        self.assertEqual(tool_msg.metadata, {})


if __name__ == "__main__":
    unittest.main()
