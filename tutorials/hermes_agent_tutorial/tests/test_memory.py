"""tests/test_memory.py —— 有界记忆、四动作、memory 工具与外部提供者并行。"""
from __future__ import annotations

import unittest

from mini_hermes.memory import (
    KeywordMemoryProvider, MemoryManager, MemoryProvider, MemoryStore, ProviderConflictError,
    memory_tool,
)


class TestMemoryStore(unittest.TestCase):
    def _store(self, mem_limit=2200, user_limit=1375):
        return MemoryStore(memory_char_limit=mem_limit, user_char_limit=user_limit)

    def test_add_ok(self):
        s = self._store()
        res = s.add("memory", "用户偏好：先给结论")
        self.assertTrue(res["success"])
        self.assertEqual(s.entries["memory"], ["用户偏好：先给结论"])

    def test_add_empty_rejected(self):
        s = self._store()
        self.assertFalse(s.add("memory", "")["success"])
        self.assertFalse(s.add("memory", "   ")["success"])

    def test_add_section_delimiter_rejected(self):
        s = self._store()
        res = s.add("memory", "条目 § 分隔")
        self.assertFalse(res["success"])
        self.assertIn("§", res["error"])

    def test_duplicate_rejected(self):
        s = self._store()
        s.add("memory", "重复条目")
        res = s.add("memory", "重复条目")
        self.assertFalse(res["success"])
        self.assertIn("重复", res["error"])

    def test_replace_ok(self):
        s = self._store()
        s.add("memory", "旧条目")
        res = s.replace("memory", "旧条目", "新条目")
        self.assertTrue(res["success"])
        self.assertEqual(s.entries["memory"], ["新条目"])

    def test_replace_not_found(self):
        s = self._store()
        self.assertFalse(s.replace("memory", "不存在", "x")["success"])

    def test_replace_empty_new_rejected(self):
        s = self._store()
        s.add("memory", "甲")
        self.assertFalse(s.replace("memory", "甲", "")["success"])

    def test_patch_ok(self):
        s = self._store()
        s.add("memory", "颜色是红色")
        res = s.patch("memory", "红色", "蓝色")
        self.assertTrue(res["success"])
        self.assertEqual(s.entries["memory"], ["颜色是蓝色"])

    def test_patch_multiple_occurrence(self):
        s = self._store()
        s.add("memory", "ab ab")
        res = s.patch("memory", "ab", "x")
        self.assertFalse(res["success"])
        self.assertIn("多次", res["error"])

    def test_remove_ok(self):
        s = self._store()
        s.add("memory", "要删")
        res = s.remove("memory", "要删")
        self.assertTrue(res["success"])
        self.assertEqual(s.entries["memory"], [])

    def test_remove_not_found(self):
        s = self._store()
        self.assertFalse(s.remove("memory", "不存在")["success"])

    def test_over_limit_preserves_original(self):
        s = self._store(mem_limit=20)
        s.add("memory", "短条目")
        res = s.add("memory", "这是一条长得超过二十字符上限的新内容")
        self.assertFalse(res["success"])
        self.assertEqual(res["failure_class"], "over_limit")
        self.assertEqual(s.entries["memory"], ["短条目"], "超限写入不得改动原内容")

    def test_usage_string(self):
        s = self._store()
        s.add("memory", "abc")
        self.assertEqual(s.usage("memory"), f"{len('abc')}/2200")


class TestMemoryTool(unittest.TestCase):
    def test_add_via_tool(self):
        s = MemoryStore()
        out = memory_tool(s, action="add", target="memory", content="工具写入")
        self.assertIn('"success": true', out)
        self.assertEqual(s.entries["memory"], ["工具写入"])

    def test_unknown_target(self):
        out = memory_tool(MemoryStore(), action="add", target="sky")
        self.assertIn("未知 target", out)

    def test_unknown_action(self):
        out = memory_tool(MemoryStore(), action="wipe", target="memory")
        self.assertIn("未知 action", out)

    def test_patch_and_remove_via_tool(self):
        s = MemoryStore()
        memory_tool(s, action="add", target="memory", content="红车")
        memory_tool(s, action="patch", target="memory", old_text="红", new_text="蓝")
        self.assertEqual(s.entries["memory"], ["蓝车"])
        memory_tool(s, action="remove", target="memory", old_text="蓝车")
        self.assertEqual(s.entries["memory"], [])


class TestKeywordProvider(unittest.TestCase):
    def test_prefetch_hit(self):
        p = KeywordMemoryProvider(notes={"BOM 成本": "按零件号汇总"})
        block = p.prefetch("BOM 成本怎么算")
        self.assertIn("按零件号汇总", block)
        self.assertEqual(p.queries, ["BOM 成本怎么算"])

    def test_prefetch_miss(self):
        p = KeywordMemoryProvider(notes={"BOM": "x"})
        self.assertEqual(p.prefetch("天气如何"), "")

    def test_system_prompt_block(self):
        p = KeywordMemoryProvider(notes={"a": "1", "b": "2"})
        self.assertIn("2 条", p.system_prompt_block())

    def test_sync_turn(self):
        p = KeywordMemoryProvider()
        p.sync_turn("用户问", "助手答")
        self.assertEqual(p.synced, [("用户问", "助手答")])


class _OfflineProvider(MemoryProvider):
    name = "offline"

    def is_available(self):
        return False

    def system_prompt_block(self):
        return ""

    def prefetch(self, query, *, session_id=""):
        return ""


class TestMemoryManager(unittest.TestCase):
    def test_build_system_prompt(self):
        s = MemoryStore()
        s.add("memory", "记住口径")
        mgr = MemoryManager(s)
        block = mgr.build_system_prompt()
        self.assertIn("MEMORY.md", block)
        self.assertIn("记住口径", block)

    def test_single_provider_constraint(self):
        mgr = MemoryManager()
        mgr.add_provider(KeywordMemoryProvider(name="p1", notes={"a": "1"}))
        with self.assertRaises(ProviderConflictError):
            mgr.add_provider(KeywordMemoryProvider(name="p2", notes={"b": "2"}))

    def test_unavailable_provider_rejected(self):
        mgr = MemoryManager()
        with self.assertRaises(ProviderConflictError):
            mgr.add_provider(_OfflineProvider())

    def test_prefetch_and_sync(self):
        mgr = MemoryManager()
        p = KeywordMemoryProvider(notes={"周报": "周五出"})
        mgr.add_provider(p)
        recall = mgr.prefetch_all("周报安排", session_id="s1")
        self.assertIn("周五出", recall)
        mgr.sync_all("用户", "答复", session_id="s1")
        self.assertEqual(p.synced, [("用户", "答复")])


if __name__ == "__main__":
    unittest.main()
