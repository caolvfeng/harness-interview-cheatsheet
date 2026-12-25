"""tests/test_persona.py —— SOUL.md、上下文文件优先级与 PersonaBundle 合并。"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes.persona import FILE_BOUNDARIES, PersonaBundle, load_context_files, load_soul, load_persona
from mini_hermes.prompt import PromptBuilder
from tests._helpers import mk_home, cleanup_home


class TestLoadSoul(unittest.TestCase):
    def test_missing_soul(self):
        home = mk_home()
        try:
            self.assertEqual(load_soul(home), "")
        finally:
            cleanup_home(home)

    def test_present_soul(self):
        home = mk_home()
        home.soul_path.write_text("  沉稳克制的个性  ", encoding="utf-8")
        try:
            self.assertEqual(load_soul(home), "沉稳克制的个性")
        finally:
            cleanup_home(home)


class TestContextFiles(unittest.TestCase):
    def test_hermes_md_overrides_agents(self):
        cwd = Path(mkdtemp())
        (cwd / "AGENTS.md").write_text("仓库约定内容", encoding="utf-8")
        (cwd / ".hermes.md").write_text("项目专属规则", encoding="utf-8")
        found = load_context_files(cwd)
        self.assertEqual(found[0][0], ".hermes.md")
        self.assertIn("项目专属规则", found[0][1])

    def test_agents_md_when_no_hermes(self):
        cwd = Path(mkdtemp())
        (cwd / "AGENTS.md").write_text("通用约定", encoding="utf-8")
        found = load_context_files(cwd)
        self.assertEqual(found[0][0], "AGENTS.md")

    def test_no_context_file(self):
        cwd = Path(mkdtemp())
        self.assertEqual(load_context_files(cwd), [])

    def test_context_files_truncated(self):
        cwd = Path(mkdtemp())
        (cwd / "AGENTS.md").write_text("x" * 5000, encoding="utf-8")
        found = load_context_files(cwd, max_chars=100)
        self.assertLessEqual(len(found[0][1]), 100)


class TestPersonaBundle(unittest.TestCase):
    def test_apply_inserts_soul_and_context(self):
        tiers = PromptBuilder.build(identity="身份")
        bundle = PersonaBundle(soul="个性", context_files=[("AGENTS.md", "约定")])
        out = bundle.apply(tiers)
        self.assertIn("# SOUL.md\n个性", out.stable[1])
        self.assertIn("# AGENTS.md\n约定", out.context)

    def test_apply_idempotent(self):
        tiers = PromptBuilder.build(identity="身份")
        bundle = PersonaBundle(soul="个性")
        bundle.apply(tiers)
        bundle.apply(tiers)
        self.assertEqual(sum("个性" in s for s in tiers.stable), 1)

    def test_load_persona(self):
        home = mk_home()
        home.soul_path.write_text("灵魂", encoding="utf-8")
        try:
            bundle = load_persona(home, Path(mkdtemp()))
            self.assertEqual(bundle.soul, "灵魂")
        finally:
            cleanup_home(home)

    def test_file_boundaries_table(self):
        self.assertEqual(len(FILE_BOUNDARIES), 5)
        for row in FILE_BOUNDARIES:
            for key in ("file", "writer", "changes", "tier", "note"):
                self.assertIn(key, row)
        files = {r["file"] for r in FILE_BOUNDARIES}
        self.assertEqual(files, {"SOUL.md", "AGENTS.md", ".hermes.md", "MEMORY.md", "USER.md"})


if __name__ == "__main__":
    unittest.main()
