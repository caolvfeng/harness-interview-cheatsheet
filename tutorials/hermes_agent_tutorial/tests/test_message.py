"""tests/test_message.py —— 内部统一消息格式、只读辅助与严格角色交替校验。"""
from __future__ import annotations

import unittest

from mini_hermes import message as M
from mini_hermes.message import (
    assistant, assistant_texts, check_pairing, content_text, estimate_tokens, tool_pairs,
    tool_result, tool_call, user, validate_alternation,
)


class TestMessageConstructors(unittest.TestCase):
    def test_system_user(self):
        self.assertEqual(M.system("hi"), {"role": "system", "content": "hi"})
        self.assertEqual(user("你好"), {"role": "user", "content": "你好"})

    def test_tool_call_dict_args(self):
        tc = tool_call("c1", "calc", {"expr": "1+1"})
        self.assertEqual(tc["id"], "c1")
        self.assertEqual(tc["type"], "function")
        self.assertEqual(tc["function"]["name"], "calc")
        # dict 参数被序列化成稳定 JSON（sort_keys）
        self.assertEqual(tc["function"]["arguments"], '{"expr": "1+1"}')

    def test_tool_call_string_args_passthrough(self):
        tc = tool_call("c1", "calc", '{"expr": "1"}')
        self.assertEqual(tc["function"]["arguments"], '{"expr": "1"}')

    def test_assistant_plain(self):
        msg = assistant("最终答复", reasoning="先想一下")
        self.assertEqual(msg["role"], "assistant")
        self.assertEqual(msg["content"], "最终答复")
        self.assertEqual(msg["reasoning"], "先想一下")
        self.assertNotIn("tool_calls", msg)

    def test_assistant_with_tool_calls(self):
        tc = tool_call("c1", "a", {})
        msg = assistant(None, [tc])
        self.assertEqual(msg["content"], "")
        self.assertEqual(msg["tool_calls"], [tc])
        self.assertNotIn("reasoning", msg)

    def test_tool_result(self):
        tr = tool_result("c1", "calc", "2")
        self.assertEqual(tr["role"], "tool")
        self.assertEqual(tr["tool_call_id"], "c1")
        self.assertEqual(tr["name"], "calc")
        self.assertEqual(tr["content"], "2")


class TestContentText(unittest.TestCase):
    def test_plain_string(self):
        self.assertEqual(content_text({"content": "abc"}), "abc")

    def test_none(self):
        self.assertEqual(content_text({"content": None}), "")

    def test_blocks_list(self):
        msg = {"content": [{"type": "text", "text": "你好"}, {"type": "text", "text": "世界"}]}
        self.assertEqual(content_text(msg), "你好世界")

    def test_non_string_scalar(self):
        self.assertEqual(content_text({"content": 123}), "123")

    def test_assistant_texts_filters(self):
        msgs = [user("q"), assistant("一"), assistant(""), assistant("二")]
        self.assertEqual(assistant_texts(msgs), ["一", "二"])


class TestEstimateTokens(unittest.TestCase):
    def test_non_empty(self):
        msgs = [user("计算一下成本"), assistant("答案是 42")]
        self.assertGreater(estimate_tokens(msgs), 0)

    def test_grows_with_text(self):
        small = [user("短"), assistant("短")]
        big = [user("短" * 50), assistant("短" * 50)]
        self.assertGreater(estimate_tokens(big), estimate_tokens(small))

    def test_counts_tool_calls(self):
        msgs = [user("q"), assistant(None, [tool_call("c1", "long_name_tool", {"k": "v"})])]
        self.assertGreater(estimate_tokens(msgs), 0)


class TestValidateAlternation(unittest.TestCase):
    def _legal(self) -> list[dict]:
        return [
            M.system("You are Hermes."),
            user("帮我算 1+1"),
            assistant(None, [tool_call("c1", "calc", {"expr": "1+1"})]),
            tool_result("c1", "calc", "2"),
            assistant("答案是 2"),
        ]

    def test_legal_sequence(self):
        self.assertEqual(validate_alternation(self._legal()), [])
        self.assertTrue(check_pairing(self._legal()))

    def test_empty_messages(self):
        self.assertIn("messages 为空", validate_alternation([]))

    def test_r1_duplicate_system(self):
        msgs = [M.system("s"), M.system("s2"), user("q"), assistant("好")]
        errs = validate_alternation(msgs)
        self.assertTrue(any("R1" in e and "重复的 system" in e for e in errs))

    def test_r1_system_not_first(self):
        msgs = [user("q"), M.system("s"), assistant("好")]
        errs = validate_alternation(msgs)
        self.assertTrue(any("system 消息必须位于最前" in e for e in errs))

    def test_r5_double_user(self):
        msgs = [M.system("s"), user("第一句"), user("第二句"), assistant("好")]
        errs = validate_alternation(msgs)
        self.assertEqual(errs, ["[2] R5 连续两条 user"])

    def test_r3_order_mismatch(self):
        msgs = [
            M.system("s"), user("q"),
            assistant(None, [tool_call("c1", "a", {}), tool_call("c2", "b", {})]),
            tool_result("c2", "b", "2"), tool_result("c1", "a", "1"),
            assistant("done"),
        ]
        errs = validate_alternation(msgs)
        self.assertTrue(any("R3" in e and "c1" in e and "c2" in e for e in errs))

    def test_r4_orphan_tool(self):
        msgs = [M.system("s"), user("q"), tool_result("c9", "a", "1"), assistant("done")]
        errs = validate_alternation(msgs)
        self.assertTrue(any("R4" in e and "c9" in e for e in errs))

    def test_r3_pending_at_end(self):
        msgs = [M.system("s"), user("q"), assistant(None, [tool_call("c1", "a", {})])]
        errs = validate_alternation(msgs)
        self.assertTrue(any("未应答的 tool_calls" in e for e in errs))
        self.assertTrue(any("R6" in e for e in errs))

    def test_r6_last_must_be_plain_assistant(self):
        msgs = [M.system("s"), user("q"), assistant("a1"), assistant("a2")]
        # 连续两条 assistant 也在 R5 下被捕获
        self.assertTrue(any("R5" in e for e in validate_alternation(msgs)))

    def test_unknown_role(self):
        msgs = [{"role": "wizard", "content": "x"}, assistant("好")]
        errs = validate_alternation(msgs)
        self.assertTrue(any("未知角色" in e for e in errs))

    def test_assistant_after_assistant_plain(self):
        msgs = [user("q"), assistant("a1"), assistant("a2")]
        errs = validate_alternation(msgs)
        self.assertTrue(any("R5" in e for e in errs))


class TestToolPairs(unittest.TestCase):
    def test_spans(self):
        paired = [
            user("u1"), assistant("a1"), user("u2"),
            assistant(None, [tool_call("c1", "t", {}), tool_call("c2", "t", {})]),
            tool_result("c1", "t", "r1"), tool_result("c2", "t", "r2"),
            assistant("a2"),
        ]
        self.assertEqual(tool_pairs(paired), [(3, 5)])

    def test_no_pair_when_no_tool_calls(self):
        self.assertEqual(tool_pairs([user("u"), assistant("a")]), [])

    def test_single_pair(self):
        msgs = [user("u"), assistant(None, [tool_call("c1", "t", {})]), tool_result("c1", "t", "r"), assistant("a")]
        self.assertEqual(tool_pairs(msgs), [(1, 2)])


if __name__ == "__main__":
    unittest.main()
