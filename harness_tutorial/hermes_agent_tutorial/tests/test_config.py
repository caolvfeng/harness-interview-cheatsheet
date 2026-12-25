"""tests/test_config.py —— 集中默认值、profile 隔离的 HERMES_HOME 路径派生。"""
from __future__ import annotations

import unittest

from mini_hermes.config import HermesConfig, HermesHome, ProfileManager
from tests._helpers import mk_home


class TestHermesConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = HermesConfig()
        self.assertEqual(cfg.max_turns, 500)
        self.assertEqual(cfg.preflight_compact_ratio, 0.50)
        self.assertEqual(cfg.hygiene_compact_ratio, 0.85)
        self.assertEqual(cfg.keep_last_messages, 20)
        self.assertEqual(cfg.context_window, 8000)
        self.assertFalse(cfg.yolo)

    def test_with_returns_copy(self):
        cfg = HermesConfig()
        changed = cfg.with_(max_turns=12, yolo=True)
        self.assertEqual(changed.max_turns, 12)
        self.assertTrue(changed.yolo)
        self.assertEqual(cfg.max_turns, 500)  # 原对象不变

    def test_list_field_independent(self):
        a = HermesConfig()
        a.fallback_providers.append("x")
        b = HermesConfig()
        self.assertEqual(b.fallback_providers, [])


class TestHermesHome(unittest.TestCase):
    def test_path_properties(self):
        home = HermesHome("/tmp/proj/home", profile="main")
        self.assertEqual(home.memory_path.name, "MEMORY.md")
        self.assertEqual(home.user_path.name, "USER.md")
        self.assertEqual(home.sessions_db.name, "sessions.db")
        self.assertEqual(home.skills_dir.name, "skills")
        self.assertEqual(home.plugins_dir.name, "plugins")
        self.assertEqual(home.cron_jobs_path.name, "jobs.json")
        self.assertEqual(home.soul_path.name, "SOUL.md")
        self.assertEqual(home.backups_dir.name, ".curator_backups")
        self.assertEqual(home.archive_dir.name, ".archive")

    def test_ensure_creates_dirs(self):
        home = mk_home()
        self.assertTrue(home.root.is_dir())
        self.assertTrue(home.memories_dir.is_dir())
        self.assertTrue(home.skills_dir.is_dir())
        self.assertTrue(home.plugins_dir.is_dir())
        self.assertTrue(home.cron_dir.is_dir())


class TestProfileManager(unittest.TestCase):
    def test_main_default_profile(self):
        pm = ProfileManager("/tmp/proj/profiles")
        self.assertEqual(pm.home("main").profile, "main")
        self.assertEqual(pm.home("default").profile, "main")
        self.assertEqual(pm.home("").profile, "main")

    def test_named_profile_isolated_dir(self):
        pm = ProfileManager("/tmp/proj/profiles")
        home = pm.home("alpha")
        self.assertEqual(home.profile, "alpha")
        self.assertIn("profiles", str(home.root))
        self.assertIn("alpha", str(home.root))

    def test_list_profiles(self):
        pm = ProfileManager("/tmp/proj/list")
        pm.home("beta").ensure()
        pm.home("gamma").ensure()
        names = pm.list_profiles()
        self.assertEqual(names[0], "main")
        self.assertIn("beta", names)
        self.assertIn("gamma", names)


if __name__ == "__main__":
    unittest.main()
