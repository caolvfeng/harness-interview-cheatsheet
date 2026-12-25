"""mini_hermes.curator —— 技能自进化：stale / archived 生命周期、合并重叠、备份、pin 与 lock。

真实源码：agent/curator.py（apply_automatic_transitions、CURATOR_REVIEW_PROMPT、should_run_now）、
agent/curator_backup.py（snapshot_skills → skills.tar.gz）、tools/skill_lock.py。
讲义第 15、25 章逐段讲。
"""
from __future__ import annotations

import shutil
import tarfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .skills import SKILL_FILE, SkillRegistry, parse_skill, render_skill


@dataclass
class CuratorReport:
    backed_up: str = ""
    marked_stale: list[str] = field(default_factory=list)
    archived: list[str] = field(default_factory=list)
    merged: list[tuple[str, str]] = field(default_factory=list)   # (保留者, 被并入并归档者)
    skipped_pinned: list[str] = field(default_factory=list)
    skipped_locked: list[str] = field(default_factory=list)
    skipped_immutable: list[str] = field(default_factory=list)    # bundled / hub 技能
    deleted: list[str] = field(default_factory=list)              # 永远是空：Curator 从不删除

    def summary(self) -> str:
        return (f"backup={self.backed_up or '-'} stale={self.marked_stale} archived={self.archived} "
                f"merged={self.merged} pinned_skip={self.skipped_pinned} locked_skip={self.skipped_locked} deleted={self.deleted}")


class Curator:
    def __init__(self, skills_dir: Path | str, *, backups_dir: Path | str | None = None, archive_dir: Path | str | None = None,
                 stale_after_days: int = 30, archive_after_days: int = 90, consolidate: bool = True, enabled: bool = True):
        self.skills_dir = Path(skills_dir)
        self.backups_dir = Path(backups_dir) if backups_dir else self.skills_dir / ".curator_backups"
        self.archive_dir = Path(archive_dir) if archive_dir else self.skills_dir / ".archive"
        self.stale_after_days = stale_after_days
        self.archive_after_days = archive_after_days
        self.consolidate = consolidate
        self.enabled = enabled
        self.runs: list[dict[str, Any]] = []
        self.epoch = 0

    # ── 备份：每次真实运行前先打一份 tar.gz 快照（保留最近 keep 份）─────────
    def backup(self, keep: int = 3) -> str:
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self.epoch += 1
        stamp = f"2026-01-01T00-00-{self.epoch:02d}Z"
        snap = self.backups_dir / stamp
        snap.mkdir(parents=True, exist_ok=True)
        archive_path = snap / "skills.tar.gz"
        with tarfile.open(archive_path, "w:gz") as tf:
            for child in sorted(self.skills_dir.iterdir()):
                if child.is_dir() and not child.name.startswith("."):
                    tf.add(child, arcname=child.name)
        snaps = sorted(p for p in self.backups_dir.iterdir() if p.is_dir())
        for old in snaps[:-keep]:
            shutil.rmtree(old)
        return str(archive_path.relative_to(self.skills_dir)).replace("\\", "/")

    # ── 工具函数 ─────────────────────────────────────────────────────────
    def _set_front(self, skill_path: Path, **changes: Any) -> None:
        front, body = parse_skill(skill_path.read_text(encoding="utf-8"))
        front.update(changes)
        passthrough = {k: v for k, v in front.items() if k not in ("name", "description")}
        skill_path.write_text(render_skill(front.get("name", skill_path.parent.name), front.get("description", ""), body, **passthrough), encoding="utf-8")

    def _archive(self, skill_dir: Path) -> None:
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        dest = self.archive_dir / skill_dir.name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.move(str(skill_dir), str(dest))

    def restore(self, name: str) -> bool:
        src = self.archive_dir / name
        if not src.is_dir():
            return False
        dest = self.skills_dir / name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.move(str(src), str(dest))
        skill_md = dest / SKILL_FILE
        if skill_md.is_file():
            self._set_front(skill_md, lifecycle="active")
        return True

    def set_pin(self, name: str, pinned: bool = True) -> None:
        self._set_front(self.skills_dir / name / SKILL_FILE, pinned=pinned)

    def set_lock(self, name: str, locked: bool = True) -> None:
        self._set_front(self.skills_dir / name / SKILL_FILE, locked=locked)

    # ── 主流程 ───────────────────────────────────────────────────────────
    def run(self, now: float | None = None, registry: SkillRegistry | None = None) -> CuratorReport:
        report = CuratorReport()
        if not self.enabled:
            self.runs.append({"skipped": "disabled"})
            return report
        now = time.time() if now is None else now
        registry = registry or SkillRegistry(self.skills_dir).scan()
        report.backed_up = self.backup()

        # 1) 自动状态迁移：active → stale → archived（跳过 pinned / locked / 非 agent 自写）
        for name, skill in list(registry.skills.items()):
            if skill.source != "agent":
                report.skipped_immutable.append(name)
                continue
            if skill.pinned:
                report.skipped_pinned.append(name)
                continue
            if skill.locked:
                report.skipped_locked.append(name)
                continue
            age_days = (now - skill.updated_ts) / 86400.0
            lifecycle = str(skill.front.get("lifecycle") or "active")
            if lifecycle == "active" and age_days >= self.stale_after_days:
                self._set_front(skill.path, lifecycle="stale")
                report.marked_stale.append(name)
            elif lifecycle == "stale" and age_days >= self.archive_after_days:
                self._archive(skill.path.parent)
                report.archived.append(name)

        # 2) 合并重叠：描述字符二元组 Jaccard ≥ 0.55 的两个 active 技能 → 保留较新的，另一个并入后归档
        if self.consolidate:
            registry.scan()
            candidates = [s for s in registry.skills.values()
                          if s.source == "agent" and not s.pinned and not s.locked
                          and str(s.front.get("lifecycle") or "active") == "active"]
            used: set[str] = set()
            for i, a in enumerate(candidates):
                if a.name in used:
                    continue
                for b in candidates[i + 1:]:
                    if b.name in used:
                        continue
                    if self._jaccard(a.description, b.description) >= 0.55:
                        keep, drop = (a, b) if a.updated_ts >= b.updated_ts else (b, a)
                        merged_body = keep.body + f"\n\n## 合并自 {drop.name}\n{drop.body}"
                        keep.path.write_text(render_skill(keep.name, keep.description, merged_body,
                                                          **{k: v for k, v in keep.front.items() if k not in ("name", "description")}),
                                             encoding="utf-8")
                        self._archive(drop.path.parent)
                        report.merged.append((keep.name, drop.name))
                        used.add(keep.name)
                        used.add(drop.name)
                        break

        self.runs.append({"report": report.summary()})
        return report

    @staticmethod
    def _jaccard(a: str, b: str) -> float:
        def grams(t: str) -> set[str]:
            t = "".join(t.split()).lower()
            return {t[i:i + 2] for i in range(len(t) - 1)} or {t}
        ga, gb = grams(str(a)), grams(str(b))
        return len(ga & gb) / max(1, len(ga | gb)) if ga and gb else 0.0