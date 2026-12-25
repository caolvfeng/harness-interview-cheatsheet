#!/usr/bin/env python3
"""demo_25_unattended_safety.py —— 第 25 章：无人值守路径上的安全边界。

对应章节：第 25 章（无人值守下的安全边界）。
真实源码：gateway/authz_mixin.py（allowlist / DM 配对）、tools/skill_lock.py、
tools/approval_yolo.py、hermes_cli/config_defaults.py:1252-1254（memory write approval）、
agent/curator.py（pin / lock / 不可变技能跳过）。
mini_hermes 模块：approval.py、curator.py、gateway.py、skills.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import (FakePlatform, GatewayRunner, HermesConfig, HermesHome, MessageEvent,
                         ScriptedModel)
from mini_hermes.approval import ApprovalPolicy
from mini_hermes.curator import Curator
from mini_hermes.skills import SkillRegistry, SkillManager, render_skill

work = fresh_dir("demo_25_unattended_safety")
config = HermesConfig()
NOW = 1767225600
OLD = 1735689600
BODY = "## When to use\n演示场景。\n\n## Steps\n1. 演示步骤。"

section("1. 同一危险命令在三种配置下的结局：交互 / 无人值守 / yolo")
cmd = "sudo apt install helper"
approver = lambda c, rules: False  # 脚本化审批人一律拒绝
matrix = {
    "交互 + 审批人放行": ApprovalPolicy(interactive=True, approver=lambda c, r: True),
    "交互 + 审批人拒绝": ApprovalPolicy(interactive=True, approver=approver),
    "无人值守（没有人可问）": ApprovalPolicy(interactive=False),
    "--yolo 跳过询问": ApprovalPolicy(interactive=True, yolo=True, approver=approver),
    "无审批回调": ApprovalPolicy(interactive=True),
}
for name, policy in matrix.items():
    kv(name, policy.check(cmd).one_line())

section("2. Gateway 授权边界：白名单放行 / 陌生 DM 配对 / 陌生群聊拒收 / hook 丢弃")
from mini_hermes.loop import AIAgent as LoopAgent

home = HermesHome(work / "gateway").ensure()
tg = FakePlatform("telegram")


def make_agent(**_: object) -> LoopAgent:
    return LoopAgent(ScriptedModel("scripted", [{"content": "已记录。"}]), home=home, config=config)


runner = GatewayRunner(
    home=home, platforms={"telegram": tg}, make_agent=make_agent,
    config=config, allowlist={"telegram:u_allow"},
    hooks=[lambda ev: {"action": "drop", "by": "spam-filter"} if "广告" in ev.text else None],
)
ok = runner.handle(MessageEvent(platform="telegram", chat_id="c_1", user_id="u_allow", text="记录成本"))
kv("白名单放行", ok.status)
pairing = runner.handle(MessageEvent(platform="telegram", chat_id="c_2", user_id="u_new", text="你好"))
kv("陌生 DM", pairing.status)
group = runner.handle(MessageEvent(platform="telegram", chat_id="g_1", user_id="u_stranger",
                                  text="在群里 @ 了机器人", chat_type="group"))
kv("陌生群聊拒收", group.status)
kv("hook 丢弃", runner.handle(MessageEvent(platform="telegram", chat_id="c_1", user_id="u_allow",
                                          text="广告 投放")).status)

section("3. 技能锁：locked 技能对任何写入都拒绝，无人值守也绕不过")
skills_dir = work / "skills"
reg = SkillRegistry(skills_dir).scan()
mgr = SkillManager(reg)
mgr.skill_manage("create", "core-report", description="核心周报流程", content=BODY)
(skills_dir / "core-report" / "SKILL.md").write_text(
    render_skill("core-report", "核心周报流程", BODY, locked=True), encoding="utf-8")
reg.scan()
try:
    mgr.skill_manage("patch", "core-report", old_text="演示步骤", new_text="改写后的步骤")
    kv("locked 写入", "未拒绝（异常）")
except PermissionError as exc:
    kv("locked 写入被拒", type(exc).__name__ + ": " + str(exc)[:40])

section("4. Curator 巡检跳过 locked / pinned / 不可变技能，从不自动删除")
write = lambda name, **front: (skills_dir / name).mkdir(parents=True, exist_ok=True) or (
    (skills_dir / name / "SKILL.md").write_text(render_skill(name, name, BODY, **front), encoding="utf-8"))
write("pinned-one", pinned=True, updated_ts=OLD)
write("bundled-one", source="bundled", updated_ts=OLD)
reg.scan()
curator = Curator(skills_dir, stale_after_days=30, archive_after_days=90)
report = curator.run(now=NOW, registry=reg)
kv("skipped_locked", report.skipped_locked)
kv("skipped_pinned", report.skipped_pinned)
kv("skipped_immutable", report.skipped_immutable)
kv("deleted（恒为空）", report.deleted)

section("5. write_approval：技能写入挂起待审，无人值守路径不能自行落盘")
pending = SkillManager(reg, write_approval=True)
res = pending.skill_manage("create", "draft-note", description="待审批笔记", content=BODY)
kv("挂起状态", res["status"])
kv("未批准前索引不可见", "draft-note" not in reg.index_block())

section("6. 三者分工：审批 / 锁定 / 沙箱各管什么")
rows = [
    ("审批 ApprovalPolicy", "终端类危险命令执行前的人工确认", "无人可问时 fail-closed 拒绝"),
    ("技能锁 lock", "技能内容不被 agent / cron / 子代理 / curator 改写或归档", "locked 写入一律拒绝"),
    ("执行后端隔离", "命令跑在 local / 容器 / 远端后端里，限制爆炸半径", "Hermes 把隔离交给可插拔后端，审批只挡命令不提供沙箱"),
]
for name, what, boundary in rows:
    kv(name, dumps({"管什么": what, "边界": boundary}))

section("结论")
kv("一句话", "cron、gateway、子代理三条无人路径上，审批缺口由 fail-closed 默认拒绝兜底；pin/lock 保护技能不被自演化改写，隔离责任在执行后端而不在审批层")
