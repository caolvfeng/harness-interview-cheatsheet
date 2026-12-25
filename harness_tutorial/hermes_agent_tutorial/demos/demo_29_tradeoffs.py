#!/usr/bin/env python3
"""demo_29_tradeoffs.py —— 第 29 章：Hermes 特色的代价与设计取舍。

对应章节：第 29 章（Hermes 特色的代价与设计取舍）。
真实源码：tools/memory_tool_store.py:175,196,432（超限 / 超长条目 / 添加溢出）、agent/curator_backup.py、
agent/system_prompt.py:4-8（三层 prompt）、gateway/run.py（会话锁）、terminal_backends/。
mini_hermes 模块：memory.py、curator.py、prompt.py、gateway.py、execution.py、session.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, MessageEvent, ScriptedModel
from mini_hermes.execution import FakeContainerBackend, LocalBackend
from mini_hermes.gateway import FakePlatform, GatewayRunner
from mini_hermes.memory import MemoryStore
from mini_hermes.message import assistant, user
from mini_hermes.prompt import FrozenPrompt
from mini_hermes.session import SessionSearch, SessionStore
from mini_hermes.skills import SkillRegistry, render_skill
from mini_hermes.curator import Curator

work = fresh_dir("demo_29_tradeoffs")
home = HermesHome(work / "home").ensure()

section("1. 取舍一：有界记忆会丢信息 → 用跨会话检索补，而不是无限堆上下文")
small = MemoryStore(home, memory_char_limit=30, user_char_limit=30)
small.add("memory", "周报口径：含税单价")
over = small.add("memory", "补充：按华东华南华北三区汇总成本明细清单")
kv("超限拒绝", dumps(over))
kv("原条目完整保留", dumps(small.entries["memory"]))

store = SessionStore(work / "sessions.db")
old = store.create_session(title="上周口径")
store.append(old, user("线束 单价 含税 口径"))
store.append(old, assistant("口径已核对：含税单价"))
hits = SessionSearch(store).search("线束 单价")
kv("检索补位命中", len(hits["hits"]) > 0)

section("2. 取舍二：自写技能会退化 → Curator 归档 + pin/lock + 备份，而不是放任堆积")
skills_dir = work / "skills"
SkillRegistry(skills_dir).scan()
(skills_dir / "draft-note").mkdir(parents=True)
(skills_dir / "draft-note" / "SKILL.md").write_text(
    render_skill("draft-note", "草稿笔记", "## When to use\n演示。", updated_ts=1735689600),
    encoding="utf-8")
curator = Curator(skills_dir, stale_after_days=30, archive_after_days=90)
report = curator.run(now=1767225600.0)
kv("备份快照存在", bool(report.backed_up))
kv("巡检迁移", report.marked_stale + report.archived)

section("3. 取舍三：长驻多平台并发 → 会话级互斥锁，同一回合不交错")
tg = FakePlatform("telegram")
runner = GatewayRunner(
    home=home, platforms={"telegram": tg},
    make_agent=lambda **kw: __import__("mini_hermes.loop", fromlist=["AIAgent"]).AIAgent(
        ScriptedModel("scripted", [{"content": "已记录。"}]), home=home, config=HermesConfig()),
    config=HermesConfig(), allowlist={"telegram:u_1"})
key = GatewayRunner.session_key(MessageEvent(platform="telegram", chat_id="c_1", user_id="u_1", text="x"))
runner.locks.setdefault(key, __import__("threading").Lock()).acquire()
busy = runner.handle(MessageEvent(platform="telegram", chat_id="c_1", user_id="u_1", text="第二条"))
kv("锁占用时新消息", busy.status)
kv("busy 文案", busy.reply)

section("4. 取舍四：缓存友好要求 prompt 会话冻结 → 新知识走快照/临时层，不破坏 stable 前缀")
store_mem = MemoryStore(home)
frozen = FrozenPrompt.from_sources(identity="You are Hermes.", memory_store=store_mem)
before = frozen.text
store_mem.add("memory", "新偏好：周报先给结论")
kv("会话中写入不改变本轮 prompt", "新偏好" not in frozen.text)
frozen.rebuild_after_compaction(store_mem)
kv("压缩边界重建后 volatile 刷新", "新偏好" in frozen.text)
kv("stable 字节一致", before.split("# MEMORY.md")[0] == frozen.text.split("# MEMORY.md")[0])

section("5. 取舍五：隔离不内建在审批层 → 交给可插拔执行后端")
local = LocalBackend(default_cwd=work)
container = FakeContainerBackend()
lr = local.run("echo hello")
cr = container.run("echo hello", env={"HERMES_ENV": "prod", "SECRET": "x"})
kv("local 后端隔离", local.isolated)
kv("容器后端隔离", container.isolated)
kv("容器只透传白名单变量", cr.env_keys)

section("6. 取舍总表：机制 → 代价 → 缓解")
tradeoffs = [
    ("有界记忆", "写满时新信息进不来", "FTS5 跨会话检索补位，关键事实落历史可搜"),
    ("技能自写", "草稿会过时、重叠", "Curator 状态机归档 + 合并 + pin/lock + tar.gz 备份"),
    ("长驻进程", "多平台并发与状态一致性成本", "会话键隔离 + 会话级锁 + 独立会话库"),
    ("冻结 prompt", "随时注入新知识与缓存前缀冲突", "记忆走会话快照，临时信息走 volatile/临时层"),
    ("执行隔离", "本地后端无沙箱", "可插拔后端（容器/SSH/无服务器）承担隔离，审批挡命令"),
]
for name, cost, mitigation in tradeoffs:
    kv(name, dumps({"代价": cost, "缓解": mitigation}))

section("结论")
kv("一句话", "学习闭环的每一环都有代价：记忆有界靠检索补、技能退化靠 Curator 修剪、并发靠锁、冻结靠快照、隔离靠后端；面试讲取舍时先讲约束，再讲对应缓解机制")
