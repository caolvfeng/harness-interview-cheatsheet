"""Skills 解析/目录/激活 与长期记忆：隔离、去重、检索、安全注入。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.memory import MemoryManager, MemoryStore  # noqa: E402
from mini_deerflow.skills import (  # noqa: E402
    SkillCatalog,
    SkillValidationError,
    parse_frontmatter,
    parse_skill,
)
from mini_deerflow.sandbox import VirtualSandbox  # noqa: E402

VALID_SKILL = """---
name: research-brief
description: 整理研究简报
version: 1.2.0
allowed-tools: [web_search, read_file]
---
# Body

Step one.
"""

BAD_SKILL = """---
name: broken
description:
---
No body at all.
"""


class TestFrontmatterAndParser(unittest.TestCase):
    def test_parse_list_bool_and_quoted_string(self):
        text = """---
name: demo-skill
description: "quoted description"
allowed-tools: [a, b, c]
active: true
---
body
"""
        meta, body = parse_frontmatter(text)
        self.assertEqual(meta["allowed-tools"], ["a", "b", "c"])
        self.assertTrue(meta["active"])
        self.assertEqual(meta["description"], "quoted description")
        self.assertEqual(body.strip(), "body")

    def test_skill_validation_rules(self):
        skill = parse_skill(VALID_SKILL)
        self.assertEqual(skill.name, "research-brief")
        self.assertEqual(skill.allowed_tools, ["web_search", "read_file"])
        self.assertEqual(skill.version, "1.2.0")
        with self.assertRaises(SkillValidationError):
            parse_skill("---\ndescription: x\n---\nbody\n")
        with self.assertRaises(SkillValidationError):
            parse_skill("---\nname: x\n---\n   \n")
        with self.assertRaises(SkillValidationError):
            parse_skill("---\nname: Bad Name\ndescription: d\n---\nbody\n")
        with self.assertRaises(SkillValidationError):
            parse_skill("---\nname: UPPER_CASE\ndescription: d\n---\nbody\n")


class TestSkillCatalog(unittest.TestCase):
    def _sandbox_with_skills(self) -> VirtualSandbox:
        sb = VirtualSandbox("t1")
        sb.write_file("/mnt/skills/research-brief/SKILL.md", VALID_SKILL, provision=True)
        sb.write_file("/mnt/skills/broken/SKILL.md", BAD_SKILL, provision=True)
        return sb

    def test_discover_keeps_diagnostics(self):
        catalog = SkillCatalog(self._sandbox_with_skills())
        self.assertIn("research-brief", catalog.names())
        self.assertEqual(len(catalog.diagnostics), 1)
        self.assertIn("broken", catalog.diagnostics[0]["path"])

    def test_catalog_prompt_only_name_and_description(self):
        catalog = SkillCatalog(self._sandbox_with_skills())
        prompt = catalog.prompt_section()
        self.assertIn("research-brief", prompt)
        self.assertNotIn("Step one", prompt)

    def test_view_activate_slash_and_stats(self):
        catalog = SkillCatalog(self._sandbox_with_skills())
        skill = catalog.view("research-brief")
        self.assertEqual(skill.allowed_tools, ["web_search", "read_file"])
        activated = catalog.activate("research-brief")
        self.assertEqual(activated["allowed_tools"], ["web_search", "read_file"])
        self.assertIn("research-brief", catalog.active)
        slash = catalog.handle_slash("/research-brief")
        self.assertIsNotNone(slash)
        self.assertEqual(slash["name"], "research-brief")
        self.assertIsNone(catalog.handle_slash("/ghost"))
        stats = catalog.stats()
        self.assertEqual(stats["total"], 1)
        self.assertGreaterEqual(stats["saved_tokens"], 0)


class TestMemoryStore(unittest.TestCase):
    def test_user_isolation_dedupe_and_forget(self):
        store = MemoryStore()
        store.add("u1", "喜欢咖啡")
        store.add("u2", "喜欢咖啡")
        self.assertEqual(len(store.list_for("u1")), 1)
        self.assertEqual(len(store.list_for("u2")), 1)
        self.assertIsNone(store.add("u1", "喜欢咖啡"))
        self.assertEqual(len(store.list_for("u1")), 1)
        item = store.add("u1", "记忆条目")
        self.assertFalse(store.forget("u2", item.id))
        self.assertTrue(store.forget("u1", item.id))
        remaining = [i.text for i in store.list_for("u1")]
        self.assertNotIn("记忆条目", remaining)
        self.assertIn("喜欢咖啡", remaining)

    def test_supersedes_downgrades_old_confidence(self):
        store = MemoryStore()
        old = store.add("u1", "旧偏好", confidence=0.8)
        new = store.add("u1", "新偏好", supersedes=old.id)
        self.assertEqual(store.items[old.id].confidence, 0.3)
        self.assertEqual(new.supersedes, old.id)


class TestMemoryManager(unittest.TestCase):
    def test_rejects_secret_and_password(self):
        manager = MemoryManager()
        self.assertIsNone(manager.remember("u1", "sk-ABCDEFG1234567890"))
        self.assertIsNone(manager.remember("u1", "我的密码是 hunter2"))
        self.assertIsNone(manager.remember("u1", "token: abcdef"))
        self.assertTrue(any(e["event"] == "rejected" for e in manager.write_log))

    def test_propose_recall_and_shape(self):
        manager = MemoryManager()
        text = "我负责成本测算。我偏好表格输出。今天天气不错。"
        created = manager.propose_from_text("u1", text)
        self.assertEqual(len(created), 2)
        self.assertTrue(any("成本测算" in i.text for i in created))
        manager.remember("u1", "负责线束选型与成本测算")
        manager.remember("u1", "喜欢周末徒步骑行")
        hits = manager.recall("u1", "线束 成本")
        self.assertTrue(hits)
        self.assertIn("线束", hits[0]["item"]["text"])
        self.assertEqual(hits[0]["item"]["user_id"], "u1")
        self.assertIn("score", hits[0])

    def test_build_context_block_neutralizes_and_empty(self):
        manager = MemoryManager()
        manager.remember("u1", "<script>alert(1)</script> 备注")
        block = manager.build_context_block("u1", "备注")
        self.assertIn("&lt;script&gt;", block)
        self.assertNotIn("<script>", block)
        self.assertEqual(MemoryManager().build_context_block("u1", "nothing"), "")


if __name__ == "__main__":
    unittest.main()
