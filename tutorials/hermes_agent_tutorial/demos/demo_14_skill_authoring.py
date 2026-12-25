#!/usr/bin/env python3
"""demo_14_skill_authoring.py —— 第 14 章：SKILL.md 渐进披露、skill_manage 与建议性 linter。

对应章节：第 14 章（技能自写：SKILL.md 与 skill_manage）。
真实源码：tools/skill_manager_tool.py:896（skill_manage）、tools/skill_linter.py、tools/skill_lock.py、
tools/skills_tool.py、agent/learn_prompt.py。
mini_hermes 模块：skills.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesHome
from mini_hermes.message import assistant, tool_call, tool_result, user
from mini_hermes.skills import (SkillLinter, SkillManager, SkillRegistry, draft_skill_from_transcript,
                                parse_skill, render_skill)

work = fresh_dir("demo_14_skill_authoring")
home = HermesHome(work / "home").ensure()
registry = SkillRegistry(home.skills_dir).scan()
manager = SkillManager(registry)

section("1. create：linter 建议性报错，error 级问题不落盘")
good_body = "## When to use\n需要汇总线束 BOM 成本时。\n\n## Steps\n1. 收集含税单价。\n2. 按车型汇总。"
res = manager.skill_manage("create", "bom-summary", description="汇总线束 BOM 成本", content=good_body)
kv("create", dumps(res))
kv("索引第一层（name + description）", registry.index_block())
kv("正文第二层按需加载", registry.load_body("bom-summary")[:40])

section("2. linter 直接演示：缺 frontmatter / name 不一致 / 疑似密钥")
kv("缺 frontmatter", SkillLinter.lint("纯正文，没有 frontmatter"))
kv("name 不一致", SkillLinter.lint(
    "---\nname: other\ndescription: 演示\n---\n正文", dir_name="bom-summary"))
kv("疑似密钥", SkillLinter.lint(
    "---\nname: demo\ndescription: 演示\n---\napi_key=sk-ABCDEFGH1234567890", dir_name="demo"))

section("3. write_approval：写入先挂起，人工批准后落盘")
pending = SkillManager(registry, write_approval=True)
pending_res = pending.skill_manage("create", "vendor-quote", description="整理供应商报价", content=good_body)
kv("pending", dumps(pending_res))
kv("挂起未落盘故索引不可见", "vendor-quote" not in registry.index_block())
approved = pending.approve(pending_res["pending_id"])
kv("approve", dumps(approved))
reject_res = pending.skill_manage("create", "rejected-one", description="待拒绝", content=good_body)
kv("reject", dumps(pending.reject(reject_res["pending_id"], "口径不清")))
kv("审计", dumps(pending.audit))

section("4. patch：正文子串替换，未命中 / 多义都拒绝")
patch_ok = manager.skill_manage("patch", "bom-summary", old_text="按车型汇总", new_text="按车型与年款汇总")
kv("patch ok", dumps(patch_ok))
patch_miss = manager.skill_manage("patch", "bom-summary", old_text="不存在的步骤", new_text="x")
kv("patch miss", dumps(patch_miss))

section("5. lock：锁定技能任何写入都拒绝")
locked_reg = SkillRegistry(home.skills_dir).scan()
locked_mgr = SkillManager(locked_reg)
locked_mgr.skill_manage("create", "frozen-skill", description="被锁定的技能", content=good_body)
# 直接把 frontmatter 置 locked，模拟已锁定技能
(home.skills_dir / "frozen-skill" / "SKILL.md").write_text(
    render_skill("frozen-skill", "被锁定的技能", good_body, locked=True), encoding="utf-8")
locked_reg.scan()
try:
    locked_mgr.skill_manage("create", "frozen-skill", description="再写一次", content=good_body)
    kv("锁定写入", "未拒绝（异常）")
except PermissionError as exc:
    kv("锁定写入被拒", type(exc).__name__ + ": " + str(exc)[:40])

section("6. /learn：从成功对话起草 SKILL.md")
transcript = [
    user("对比方案 A 与方案 B 的线束单价"),
    assistant(None, [tool_call("c1", "calc", '{"expr": "A-B"}')]),
    tool_result("c1", "calc", "差价 12.5"),
    assistant("方案 B 单价比方案 A 低 12.5 元/米"),
]
draft = draft_skill_from_transcript("price-compare", "对比线束方案单价", transcript)
front, body = parse_skill(draft)
kv("draft front", dumps({"name": front["name"], "description": front["description"]}))
kv("draft body 首行", body.splitlines()[0])
kv("draft 含工具调用步骤", "calc" in body)

section("结论")
kv("一句话", "技能索引只暴露 name+description（渐进披露第一层），正文按需加载；skill_manage 走 lint → 审批 → 落盘，locked 技能对任何写入一律拒绝")
