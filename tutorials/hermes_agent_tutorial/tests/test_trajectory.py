"""tests/test_trajectory.py —— 脱敏、ShareGPT 导出、校验与批量导出。"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes import message as M
from mini_hermes.trajectory import (
    batch_export, redact, save_trajectory, to_sharegpt, validate_sharegpt,
)


class TestRedact(unittest.TestCase):
    def test_api_key(self):
        self.assertNotIn("sk-abcdef1234567890", redact("key sk-abcdef1234567890"))

    def test_email(self):
        out = redact("联系 alice@example.com")
        self.assertNotIn("alice@example.com", out)

    def test_phone(self):
        out = redact("手机 13812345678")
        self.assertNotIn("13812345678", out)

    def test_password(self):
        out = redact("password=secret123")
        self.assertIn("REDACTED", out)


class TestToShareGPT(unittest.TestCase):
    def test_roles_and_blocks(self):
        msgs = [
            M.user("查成本"),
            M.assistant(None, [M.tool_call("c1", "query", '{"t": "bom"}')]),
            M.tool_result("c1", "query", "结果"),
            M.assistant("已汇总", reasoning="先核对"),
        ]
        traj = to_sharegpt(msgs, system="系统设定")
        conv = traj["conversations"]
        self.assertEqual(conv[0]["from"], "system")
        self.assertEqual(conv[1]["from"], "human")
        self.assertEqual(conv[2]["from"], "gpt")
        self.assertIn("tool_call", conv[2]["value"])
        self.assertEqual(conv[3]["from"], "tool")
        self.assertEqual(conv[4]["from"], "gpt")
        self.assertIn("<think>", conv[4]["value"])
        self.assertEqual(traj["meta"]["format"], "sharegpt")

    # 【原缺陷 D-03，已修复】redact_enabled=False 曾不生效：_one() 先无条件脱敏、
    # 再走 fix 回调，开关被绕过。现在 _one() 只做 strip，脱敏统一由 fix 决定。
    def test_redact_disabled(self):
        msgs = [M.user("联系 alice@example.com")]
        traj = to_sharegpt(msgs, redact_enabled=False)
        self.assertIn("alice@example.com", traj["conversations"][0]["value"])


class TestValidate(unittest.TestCase):
    def _valid(self):
        return {"conversations": [
            {"from": "human", "value": "你好"},
            {"from": "gpt", "value": "你好呀"},
        ]}

    def test_valid(self):
        self.assertEqual(validate_sharegpt(self._valid()), [])

    def test_empty_conversations(self):
        self.assertTrue(validate_sharegpt({"conversations": []}))

    def test_bad_structure(self):
        obj = {"conversations": [{"from": "human", "value": "x", "extra": 1}]}
        self.assertTrue(any("结构" in e for e in validate_sharegpt(obj)))

    def test_unknown_from(self):
        obj = {"conversations": [{"from": "wizard", "value": "x"}]}
        self.assertTrue(any("未知 from" in e for e in validate_sharegpt(obj)))

    def test_consecutive_human(self):
        obj = {"conversations": [
            {"from": "human", "value": "a"}, {"from": "human", "value": "b"},
            {"from": "gpt", "value": "c"},
        ]}
        self.assertTrue(any("连续两条 human" in e for e in validate_sharegpt(obj)))

    def test_last_must_be_gpt(self):
        obj = {"conversations": [
            {"from": "human", "value": "a"}, {"from": "tool", "value": "t"},
        ]}
        self.assertTrue(any("末条必须是 gpt" in e for e in validate_sharegpt(obj)))

    def test_missing_human_gpt(self):
        obj = {"conversations": [{"from": "tool", "value": "t"}, {"from": "tool", "value": "u"}]}
        self.assertTrue(any("human/gpt" in e for e in validate_sharegpt(obj)))


class TestSaveAndBatch(unittest.TestCase):
    def test_save_trajectory_completed_flag(self):
        path = Path(mkdtemp()) / "traj.json"
        save_trajectory({"conversations": []}, path, completed=False)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(data["meta"]["completed"])

    def test_batch_export_marks_valid(self):
        sessions = [[M.user("问题一"), M.assistant("答复一")], [M.user("问题二"), M.assistant("答复二")]]
        out = batch_export(sessions, system="sys")
        self.assertEqual(len(out), 2)
        self.assertTrue(all(t["meta"]["valid"] for t in out))
        self.assertEqual(out[0]["meta"]["task_id"], "task_001")


if __name__ == "__main__":
    unittest.main()
