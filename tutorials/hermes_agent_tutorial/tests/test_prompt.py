"""tests/test_prompt.py —— 三层组装、冻结快照、临时层与 Anthropic 缓存断点。"""
from __future__ import annotations

import unittest

from mini_hermes import message as M
from mini_hermes.prompt import (
    CachePlan, FrozenPrompt, PromptBuilder, PromptTiers, VolatileLayer,
)
from mini_hermes.memory import MemoryStore


class TestPromptBuilder(unittest.TestCase):
    def test_layers(self):
        tiers = PromptBuilder.build(
            identity="身份", soul="个性", tool_guidance="用工具", skills_index="- s: 技能",
            context_files=[("AGENTS.md", "约定")], memory_snapshot="记忆", user_profile="画像",
            date_line="2026-01-01")
        self.assertEqual(tiers.stable[0], "身份")
        self.assertIn("# SOUL.md\n个性", tiers.stable[1])
        self.assertIn("# Tool guidance", "".join(tiers.stable))
        self.assertEqual(tiers.context, ["# AGENTS.md\n约定"])
        self.assertTrue(any("MEMORY.md" in v for v in tiers.volatile))
        self.assertTrue(any("USER.md" in v for v in tiers.volatile))
        self.assertTrue(any("Date" in v for v in tiers.volatile))

    def test_render_order(self):
        tiers = PromptTiers(stable=["S"], context=["C"], volatile=["V"])
        self.assertEqual(tiers.render(), "S\n\nC\n\nV")

    def test_section_names(self):
        tiers = PromptBuilder.build(identity="甲")
        names = tiers.section_names()
        self.assertIn("stable", names)
        self.assertEqual(names["stable"], ["甲"])


class TestFrozenPrompt(unittest.TestCase):
    def test_from_sources_memory_snapshot(self):
        store = MemoryStore()
        store.add("memory", "旧记忆")
        frozen = FrozenPrompt.from_sources(identity="身份", memory_store=store)
        self.assertIn("旧记忆", frozen.text)
        self.assertEqual(frozen.build_count, 1)

    def test_mid_session_memory_change_not_reflected(self):
        store = MemoryStore()
        frozen = FrozenPrompt.from_sources(identity="身份", memory_store=store)
        store.add("memory", "会话中途新增")
        self.assertNotIn("会话中途新增", frozen.text)
        self.assertEqual(frozen.build_count, 1)

    def test_rebuild_preserves_stable_refreshes_volatile(self):
        store = MemoryStore()
        frozen = FrozenPrompt.from_sources(identity="身份", memory_store=store)
        stable_before = frozen.tiers.render_tier("stable")
        store.add("memory", "新记忆")
        frozen.rebuild_after_compaction(store)
        self.assertEqual(frozen.tiers.render_tier("stable"), stable_before)
        self.assertIn("新记忆", frozen.text)
        self.assertEqual(frozen.build_count, 2)


class TestVolatileLayer(unittest.TestCase):
    def test_appends_to_last_user(self):
        msgs = [M.system("s"), M.user("q1"), M.assistant("a"), M.user("q2")]
        out = VolatileLayer(["预算紧张"]).applied(msgs)
        self.assertIn("system-notice", out[-1]["content"])
        self.assertIn("q2", out[-1]["content"])
        # 第一条 user 未被改动
        self.assertEqual(msgs[1]["content"], "q1")

    def test_empty_notices_returns_same(self):
        msgs = [M.user("q")]
        out = VolatileLayer().applied(msgs)
        self.assertEqual(out, msgs)


class TestCachePlan(unittest.TestCase):
    def test_marker_block_ttl(self):
        plan = CachePlan(ttl="5m")
        self.assertEqual(plan.marker_block(), {"type": "ephemeral", "ttl": "5m"})
        plan0 = CachePlan(ttl="")
        self.assertEqual(plan0.marker_block(), {"type": "ephemeral"})

    def test_mark_system_stable_context_cached(self):
        tiers = PromptBuilder.build(identity="S", context_files=[("A.md", "C")], memory_snapshot="V")
        blocks = CachePlan().mark_system(tiers)
        self.assertEqual(blocks[0]["cache_control"], {"type": "ephemeral", "ttl": "5m"})
        self.assertIn("cache_control", blocks[1])
        self.assertNotIn("cache_control", blocks[2])  # volatile 不打缓存

    def test_mark_messages_last_non_system(self):
        msgs = [M.system("s"), M.user("q"), M.assistant("a")]
        out = CachePlan().mark_messages(msgs)
        self.assertIn("cache_control", out[-1])
        self.assertNotIn("cache_control", out[0])


if __name__ == "__main__":
    unittest.main()
