#!/usr/bin/env python3
"""demo_15_curator_lifecycle.py —— 第 15 章：技能自进化，stale/archived 生命周期、合并与备份。

对应章节：第 15 章（技能自进化与 Curator）。
真实源码：agent/curator.py:210（apply_automatic_transitions）、agent/curator.py:293（CURATOR_REVIEW_PROMPT）、
agent/curator_backup.py:183（snapshot_skills）。
mini_hermes 模块：curator.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes.curator import Curator
from mini_hermes.skills import SkillRegistry, render_skill

work = fresh_dir("demo_15_curator_lifecycle")
skills_dir = work / "skills"
NOW = 1767225600          # 2026-01-01 00:00:00 UTC（固定假时钟）
OLD = 1735689600          # 2025-01-01 00:00:00 UTC（约 365 天前）
BODY = "## When to use\n演示场景。\n\n## Steps\n1. 演示步骤。"


def write_skill(name: str, description: str, **front) -> None:
    d = skills_dir / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(render_skill(name, description, BODY, **front), encoding="utf-8")


section("1. 播种：自写 / pinned / locked / bundled / 重叠技能")
write_skill("cost-summary", "汇总线束 BOM 成本明细", source="agent", updated_ts=OLD)
write_skill("vendor-quote", "整理供应商线束报价清单", source="agent", lifecycle="stale", updated_ts=OLD)
write_skill("pinned-report", "每周 pinned 成本报告", source="agent", pinned=True, updated_ts=OLD)
write_skill("locked-skill", "锁定的技能", source="agent", locked=True, updated_ts=OLD)
write_skill("bundled-note", "bundled 自带技能不可变", source="bundled", updated_ts=OLD)
write_skill("bom-a", "汇总线束 BOM 成本明细", source="agent", updated_ts=NOW)
write_skill("bom-b", "汇总线束 BOM 成本明细清单", source="agent", updated_ts=NOW)

registry = SkillRegistry(skills_dir).scan()
kv("初始技能数", len(registry.skills))

section("2. 第一次巡检：备份 → 状态迁移 → 重叠合并")
curator = Curator(skills_dir, stale_after_days=30, archive_after_days=90, consolidate=True)
report = curator.run(now=NOW, registry=registry)
kv("backup", report.backed_up)
kv("marked_stale", report.marked_stale)
kv("archived", report.archived)
kv("merged", report.merged)
kv("skipped_pinned", report.skipped_pinned)
kv("skipped_locked", report.skipped_locked)
kv("skipped_immutable", report.skipped_immutable)
kv("deleted（Curator 从不删除）", report.deleted)
kv("summary", report.summary())

section("3. 巡检后磁盘：active 技能与归档目录")
registry.scan()
kv("现存技能", sorted(registry.skills))
archive_dir = skills_dir / ".archive"
kv("归档技能", sorted(p.name for p in archive_dir.iterdir()) if archive_dir.is_dir() else [])

section("4. 被合并者已归档，保留者正文并入重叠内容")
keep = registry.skills.get("bom-a") or registry.skills.get("bom-b")
kv("保留者", keep.name if keep else "-")
kv("保留者正文含合并标记", keep is not None and "合并自" in keep.body)

section("5. 恢复：归档技能可还原回 active")
restored = curator.restore("vendor-quote")
kv("restore 成功", restored)
registry.scan()
kv("恢复后现存", sorted(registry.skills))

section("6. 关闭开关：disabled 巡检直接跳过")
off = Curator(skills_dir, enabled=False)
off_report = off.run(now=NOW)
kv("disabled report marked_stale", off_report.marked_stale)
kv("disabled runs", dumps(off.runs))

section("结论")
kv("一句话", "Curator 每次先打 tar.gz 备份，再把超龄自写技能 active→stale→archived，pinned/locked/不可变技能跳过，重叠技能合并归档；它只归档不删除")
