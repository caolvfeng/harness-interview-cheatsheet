"""tests/test_curator.py —— 生命周期迁移、备份、pin/lock、合并重叠与禁用开关。"""
from __future__ import annotations

import tarfile
import time
import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes.curator import Curator
from mini_hermes.skills import render_skill, SkillRegistry


def _write_skill(root: Path, name: str, *, description: str = "描述", body: str = "正文",
                 source: str = "agent", age_days: float = 0, lifecycle: str = "active",
                 pinned: bool = False, locked: bool = False, updated_ts: float | None = None) -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    ts = updated_ts if updated_ts is not None else time.time() - age_days * 86400
    text = render_skill(name, description, body, source=source, lifecycle=lifecycle,
                        pinned=pinned, locked=locked, updated_ts=ts)
    (d / "SKILL.md").write_text(text, encoding="utf-8")
    return d


class TestBackup(unittest.TestCase):
    def test_backup_creates_targz(self):
        root = Path(mkdtemp()) / "skills"
        _write_skill(root, "alpha", body="内容")
        cur = Curator(root)
        rel = cur.backup()
        archive = root / rel
        self.assertTrue(archive.is_file())
        with tarfile.open(archive, "r:gz") as tf:
            self.assertIn("alpha", tf.getnames())

    def test_backup_keeps_recent(self):
        root = Path(mkdtemp()) / "skills"
        _write_skill(root, "alpha")
        cur = Curator(root)
        cur.backup()
        cur.backup()
        cur.backup(keep=1)
        snaps = [p for p in cur.backups_dir.iterdir() if p.is_dir()]
        self.assertEqual(len(snaps), 1)


class TestLifecycle(unittest.TestCase):
    def setUp(self):
        self.root = Path(mkdtemp()) / "skills"
        self.now = time.time()

    def test_active_becomes_stale(self):
        _write_skill(self.root, "old", age_days=40, lifecycle="active")
        cur = Curator(self.root, stale_after_days=30, archive_after_days=90)
        rep = cur.run(now=self.now)
        self.assertEqual(rep.marked_stale, ["old"])
        self.assertIn("stale", (self.root / "old" / "SKILL.md").read_text(encoding="utf-8"))

    def test_stale_becomes_archived(self):
        _write_skill(self.root, "old", age_days=120, lifecycle="stale")
        cur = Curator(self.root, stale_after_days=30, archive_after_days=90)
        rep = cur.run(now=self.now)
        self.assertEqual(rep.archived, ["old"])
        self.assertFalse((self.root / "old").exists())
        self.assertTrue((cur.archive_dir / "old").is_dir())

    def test_pinned_skipped(self):
        _write_skill(self.root, "pin", age_days=40, pinned=True)
        cur = Curator(self.root)
        rep = cur.run(now=self.now)
        self.assertEqual(rep.skipped_pinned, ["pin"])

    def test_locked_skipped(self):
        _write_skill(self.root, "lock", age_days=40, locked=True)
        cur = Curator(self.root)
        rep = cur.run(now=self.now)
        self.assertEqual(rep.skipped_locked, ["lock"])

    def test_immutable_skipped(self):
        _write_skill(self.root, "bundled", age_days=40, source="bundled")
        cur = Curator(self.root)
        rep = cur.run(now=self.now)
        self.assertEqual(rep.skipped_immutable, ["bundled"])

    def test_restore(self):
        _write_skill(self.root, "alpha", age_days=120, lifecycle="stale")
        cur = Curator(self.root, archive_after_days=90)
        cur.run(now=self.now)
        self.assertTrue(cur.restore("alpha"))
        self.assertTrue((self.root / "alpha").is_dir())
        self.assertFalse(cur.restore("ghost"))


class TestPinLock(unittest.TestCase):
    def test_set_pin_and_lock(self):
        root = Path(mkdtemp()) / "skills"
        _write_skill(root, "alpha")
        cur = Curator(root)
        cur.set_pin("alpha", True)
        self.assertTrue(SkillRegistry(root).scan().skills["alpha"].pinned)
        cur.set_lock("alpha", True)
        self.assertTrue(SkillRegistry(root).scan().skills["alpha"].locked)


class TestConsolidate(unittest.TestCase):
    def test_merge_overlapping(self):
        root = Path(mkdtemp()) / "skills"
        now = time.time()
        _write_skill(root, "first", description="每周成本汇总报表生成口径", body="第一份",
                     updated_ts=now - 100)
        _write_skill(root, "second", description="每周成本汇总报表生成口径", body="第二份",
                     updated_ts=now)
        cur = Curator(root, consolidate=True)
        rep = cur.run(now=now)
        self.assertEqual(len(rep.merged), 1)
        keep, drop = rep.merged[0]
        self.assertEqual(keep, "second")  # 较新者保留
        self.assertFalse((root / drop).exists())
        merged = (root / keep / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("第一份", merged)
        self.assertIn("第二份", merged)

    def test_disabled_curator_noop(self):
        root = Path(mkdtemp()) / "skills"
        _write_skill(root, "alpha", age_days=40)
        cur = Curator(root, enabled=False)
        rep = cur.run(now=time.time())
        self.assertEqual(rep.marked_stale, [])
        self.assertEqual(rep.archived, [])

    def test_jaccard(self):
        self.assertEqual(Curator._jaccard("abc", "abc"), 1.0)
        self.assertEqual(Curator._jaccard("xyz", "abc"), 0.0)


if __name__ == "__main__":
    unittest.main()
