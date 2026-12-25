"""tests/test_skills.py —— SKILL.md 解析/渲染、linter、注册表、SkillManager 与草稿生成。"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes.skills import (
    SkillLinter, SkillLockError, SkillManager, SkillRegistry, draft_skill_from_transcript,
    parse_skill, render_skill,
)
from mini_hermes import message as M


class TestParseRender(unittest.TestCase):
    def test_parse_frontmatter(self):
        text = "---\nname: demo\ndescription: 演示\npinned: true\ntags: [a, b]\nscore: 1.5\n---\n正文"
        front, body = parse_skill(text)
        self.assertEqual(front["name"], "demo")
        self.assertTrue(front["pinned"])
        self.assertEqual(front["tags"], ["a", "b"])
        self.assertEqual(front["score"], 1.5)
        self.assertEqual(body, "正文")

    def test_parse_no_frontmatter(self):
        front, body = parse_skill("纯正文")
        self.assertEqual(front, {})
        self.assertEqual(body, "纯正文")

    def test_parse_quoted_string(self):
        front, _ = parse_skill('---\nname: "引号名"\n---\nx')
        self.assertEqual(front["name"], "引号名")

    def test_render_roundtrip(self):
        text = render_skill("demo", "演示", "正文内容", pinned=True, source="agent")
        front, body = parse_skill(text)
        self.assertEqual(front["name"], "demo")
        self.assertEqual(front["pinned"], True)
        self.assertEqual(body, "正文内容")


class TestLinter(unittest.TestCase):
    def _lint(self, text, dir_name=None):
        return SkillLinter.lint(text, dir_name=dir_name)

    def test_missing_frontmatter(self):
        issues = self._lint("没有头")
        self.assertEqual(issues[0]["code"], "E001")

    def test_missing_name_description(self):
        text = "---\n---\n正文"
        codes = {i["code"] for i in self._lint(text)}
        self.assertIn("E002", codes)

    def test_name_mismatch(self):
        text = render_skill("alpha", "描述", "正文")
        issues = self._lint(text, dir_name="beta")
        self.assertTrue(any(i["code"] == "E003" for i in issues))

    def test_long_description_warns(self):
        text = render_skill("x", "d" * 130, "正文")
        issues = self._lint(text, dir_name="x")
        self.assertTrue(any(i["code"] == "W101" for i in issues))

    def test_secret_detected(self):
        text = render_skill("x", "描述", "token: sk-abcdef1234567890")
        issues = self._lint(text, dir_name="x")
        self.assertTrue(any(i["code"] == "W103" for i in issues))

    def test_missing_when_to_use_warns(self):
        text = render_skill("x", "描述", "只有正文")
        issues = self._lint(text, dir_name="x")
        self.assertTrue(any(i["code"] == "W105" for i in issues))


def _skill_dir() -> Path:
    return Path(mkdtemp()) / "skills"


class TestSkillRegistry(unittest.TestCase):
    def _populate(self, root: Path) -> None:
        (root / "weekly").mkdir(parents=True)
        (root / "weekly" / "SKILL.md").write_text(
            render_skill("weekly", "每周成本报告", "## When to use\n周报场景\n## Steps\n1. 汇总"),
            encoding="utf-8")
        (root / "csv" / "references").mkdir(parents=True)
        (root / "csv" / "SKILL.md").write_text(
            render_skill("csv", "CSV 处理", "## When to use\n表格"), encoding="utf-8")
        (root / "csv" / "references" / "schema.md").write_text("列定义", encoding="utf-8")

    def test_scan_and_index(self):
        root = _skill_dir()
        self._populate(root)
        reg = SkillRegistry(root).scan()
        self.assertEqual(set(reg.skills), {"weekly", "csv"})
        index = reg.index_block()
        self.assertIn("weekly: 每周成本报告", index)

    def test_load_body(self):
        root = _skill_dir()
        self._populate(root)
        reg = SkillRegistry(root).scan()
        self.assertIn("周报场景", reg.load_body("weekly"))

    def test_match(self):
        root = _skill_dir()
        self._populate(root)
        reg = SkillRegistry(root).scan()
        self.assertIn("weekly", reg.match("每周成本报告"))

    def test_read_reference(self):
        root = _skill_dir()
        self._populate(root)
        reg = SkillRegistry(root).scan()
        self.assertEqual(reg.read_reference("csv", "schema.md"), "列定义")

    def test_reference_traversal_blocked(self):
        root = _skill_dir()
        self._populate(root)
        reg = SkillRegistry(root).scan()
        with self.assertRaises(PermissionError):
            reg.read_reference("csv", "../../escape.md")


class TestSkillManager(unittest.TestCase):
    def setUp(self):
        self.root = _skill_dir()
        self.reg = SkillRegistry(self.root).scan()
        self.mgr = SkillManager(self.reg)

    def test_create_written(self):
        res = self.mgr.skill_manage("create", "alpha", content="## When to use\n场景\n步骤一")
        self.assertTrue(res["success"])
        self.assertEqual(res["status"], "written")
        self.assertIn("alpha", self.reg.skills)

    def test_create_lint_failed(self):
        res = self.mgr.skill_manage("create", "alpha", content="---\n---\n无头正文")
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "lint_failed")

    def test_patch_ok(self):
        self.mgr.skill_manage("create", "alpha", content="## When to use\n红车\n步骤")
        res = self.mgr.skill_manage("patch", "alpha", old_text="红车", new_text="蓝车")
        self.assertTrue(res["success"])
        self.assertIn("蓝车", self.reg.load_body("alpha"))

    def test_patch_not_found_skill(self):
        res = self.mgr.skill_manage("patch", "ghost", old_text="x", new_text="y")
        self.assertEqual(res["status"], "not_found")

    def test_patch_ambiguous(self):
        self.mgr.skill_manage("create", "alpha", content="## When to use\nab ab\n步骤")
        res = self.mgr.skill_manage("patch", "alpha", old_text="ab", new_text="x")
        self.assertEqual(res["status"], "ambiguous")

    def test_patch_old_text_missing(self):
        self.mgr.skill_manage("create", "alpha", content="## When to use\n甲\n步骤")
        res = self.mgr.skill_manage("patch", "alpha", old_text="不存在", new_text="y")
        self.assertEqual(res["status"], "not_found")

    def test_locked_skill_rejects_write(self):
        self.mgr.skill_manage("create", "alpha", content="## When to use\n场景\n步骤")
        self.reg.skills["alpha"].front["locked"] = True
        with self.assertRaises(SkillLockError):
            self.mgr.skill_manage("create", "alpha", content="新正文")

    def test_pending_approval_flow(self):
        mgr = SkillManager(self.reg, write_approval=True)
        res = mgr.skill_manage("create", "beta", content="## When to use\n场景\n步骤")
        self.assertEqual(res["status"], "pending")
        pid = res["pending_id"]
        approved = mgr.approve(pid)
        self.assertTrue(approved["success"])
        self.assertEqual(approved["status"], "written")
        # 拒绝分支
        res2 = mgr.skill_manage("create", "gamma", content="## When to use\n场景\n步骤")
        rejected = mgr.reject(res2["pending_id"], "人工拒绝")
        self.assertEqual(rejected["status"], "rejected")

    def test_approve_unknown_pending(self):
        self.assertFalse(self.mgr.approve("nope")["success"])

    def test_bad_action(self):
        res = self.mgr.skill_manage("burn", "alpha")
        self.assertEqual(res["status"], "bad_action")


class TestDraft(unittest.TestCase):
    def test_draft_from_transcript(self):
        transcript = [
            M.user("查成本"),
            M.assistant(None, [M.tool_call("c1", "query", '{"table": "bom"}')]),
            M.assistant("已汇总"),
        ]
        skill = draft_skill_from_transcript("cost-report", "成本周报", transcript)
        front, body = parse_skill(skill)
        self.assertEqual(front["name"], "cost-report")
        self.assertIn("query", body)
        self.assertIn("已汇总", body)


if __name__ == "__main__":
    unittest.main()
