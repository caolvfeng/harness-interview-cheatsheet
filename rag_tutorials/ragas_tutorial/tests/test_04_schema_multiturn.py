# -*- coding: utf-8 -*-
"""test_04_schema_multiturn.py —— schema.py：Human/AIMessage/ToolMessage 与 MultiTurnSample 次序校验。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import ValidationError  # noqa: E402
from mini_ragas.schema import (  # noqa: E402
    AIMessage,
    EvaluationDataset,
    HumanMessage,
    MultiTurnSample,
    ToolMessage,
)


class TestMessages(unittest.TestCase):
    def test_human_message(self) -> None:
        m = HumanMessage("你好")
        self.assertEqual(m.role, "human")
        self.assertEqual(m.to_dict(), {"role": "human", "content": "你好"})

    def test_ai_message_without_tool_calls(self) -> None:
        m = AIMessage("直接回答")
        self.assertIsNone(m.tool_calls)
        payload = m.to_dict()
        self.assertNotIn("tool_calls", payload)

    def test_ai_message_with_tool_calls(self) -> None:
        calls = [{"name": "query", "args": {"k": "v"}, "id": "c1"}]
        m = AIMessage("", tool_calls=calls)
        self.assertEqual(m.tool_calls, calls)
        self.assertEqual(m.to_dict()["tool_calls"], calls)

    def test_tool_message(self) -> None:
        m = ToolMessage("运单在途", "c1")
        self.assertEqual(m.role, "tool")
        self.assertEqual(
            m.to_dict(),
            {"role": "tool", "content": "运单在途", "tool_call_id": "c1"},
        )


class TestMultiTurnSampleValid(unittest.TestCase):
    def _sample(self) -> MultiTurnSample:
        return MultiTurnSample(
            user_input=[
                HumanMessage("查冷链运单"),
                AIMessage("", tool_calls=[
                    {"name": "query_shipment", "args": {"route": "深"}, "id": "c1"},
                ]),
                ToolMessage("在途", "c1"),
                AIMessage("温控正常。"),
            ],
            reference="运单在途，温控正常。",
            reference_tool_calls=[{"name": "query_shipment", "args": {"route": "深"}}],
            reference_topics=["冷链", "温控"],
        )

    def test_valid_sequence_constructs(self) -> None:
        sample = self._sample()
        self.assertEqual(len(sample.user_input), 4)

    def test_response_is_last_ai_message(self) -> None:
        self.assertEqual(self._sample().response, "温控正常。")

    def test_tool_calls_property_collects_all(self) -> None:
        calls = self._sample().tool_calls
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["name"], "query_shipment")

    def test_to_dict_expands_messages(self) -> None:
        payload = self._sample().to_dict()
        self.assertEqual(payload["user_input"][0]["role"], "human")
        self.assertEqual(payload["reference_topics"], ["冷链", "温控"])

    def test_get_column(self) -> None:
        sample = self._sample()
        self.assertEqual(sample.get("reference"), "运单在途，温控正常。")
        self.assertIsNone(sample.get("rubrics"))

    def test_tool_message_following_tool_message_ok(self) -> None:
        sample = MultiTurnSample(
            user_input=[
                HumanMessage("q"),
                AIMessage("", tool_calls=[{"name": "a", "id": "c1"}]),
                ToolMessage("r1", "c1"),
                ToolMessage("r2", "c1"),
            ],
        )
        self.assertEqual(len(sample.user_input), 4)


class TestMultiTurnValidation(unittest.TestCase):
    def test_non_list_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            MultiTurnSample(user_input="一段对话字符串")  # type: ignore[arg-type]
        self.assertIn("must be a list", str(ctx.exception))

    def test_tool_message_first_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            MultiTurnSample(user_input=[ToolMessage("r", "c1")])
        self.assertIn("cannot appear before any AIMessage", str(ctx.exception))
        self.assertIn("position 0", str(ctx.exception))

    def test_tool_after_ai_without_tool_calls_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            MultiTurnSample(user_input=[
                HumanMessage("q"),
                AIMessage("普通回答"),
                ToolMessage("r", "c1"),
            ])
        self.assertIn("must follow an AIMessage with tool_calls", str(ctx.exception))
        self.assertIn("position 2", str(ctx.exception))

    def test_unknown_message_type_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            MultiTurnSample(user_input=[HumanMessage("q"), object()])  # type: ignore[list-item]
        self.assertIn("unsupported message type", str(ctx.exception))

    def test_human_only_sequence_ok(self) -> None:
        sample = MultiTurnSample(user_input=[HumanMessage("q1"), HumanMessage("q2")])
        self.assertEqual(len(sample.user_input), 2)


class TestMultiTurnFromList(unittest.TestCase):
    def test_from_list_detects_message_list(self) -> None:
        ds = EvaluationDataset.from_list([{
            "user_input": [
                {"role": "human", "content": "q"},
                {"role": "assistant", "content": "a"},
            ],
            "reference": "g",
        }])
        self.assertTrue(ds.is_multi_turn())
        self.assertIsInstance(ds[0], MultiTurnSample)
        self.assertEqual(ds[0].response, "a")

    def test_from_list_roundtrip_dict_messages(self) -> None:
        ds = EvaluationDataset.from_list([{
            "user_input": [
                {"role": "human", "content": "q"},
                {"role": "assistant", "content": "a",
                 "tool_calls": [{"name": "t", "id": "c1"}]},
                {"role": "tool", "content": "r", "tool_call_id": "c1"},
            ],
        }])
        restored = EvaluationDataset.from_list(ds.to_list())
        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0].tool_calls[0]["name"], "t")

    def test_unsupported_message_role_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EvaluationDataset.from_list([{
                "user_input": [{"role": "system", "content": "x"}],
            }])


if __name__ == "__main__":
    unittest.main()
