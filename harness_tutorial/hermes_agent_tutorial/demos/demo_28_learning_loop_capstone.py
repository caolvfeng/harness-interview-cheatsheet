#!/usr/bin/env python3
"""demo_28_learning_loop_capstone.py —— 第 28 章：综合案例，一条会学习的每周任务闭环。

对应章节：第 28 章（综合案例：一条会学习的每周任务）。
真实源码：gateway/run.py、tools/memory_tool.py、tools/skill_manager_tool.py、agent/curator.py、
cron/scheduler.py、tools/session_search_tool.py、agent/trajectory.py。
mini_hermes 模块：全包（memory / skills / curator / cron / session / loop）。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, ScriptedModel
from mini_hermes.cron import CronScheduler, CronStore
from mini_hermes.loop import AIAgent
from mini_hermes.memory import MemoryStore
from mini_hermes.message import assistant, tool_call, tool_result, user
from mini_hermes.session import SessionSearch, SessionStore
from mini_hermes.skills import SkillManager, SkillRegistry, draft_skill_from_transcript

work = fresh_dir("demo_28_learning_loop_capstone")
home = HermesHome(work / "home").ensure()
config = HermesConfig()
chain: list[str] = []

section("1. 上周会话埋事实：新会话不靠记忆，靠 session_search 找回出处")
store = SessionStore(home.sessions_db)
old_sid = store.create_session(title="上周线束单价", platform="gateway")
store.append(old_sid, user("线束 单价 方案 A 方案 B 对比"))
store.append(old_sid, assistant("方案 B 单价比方案 A 低 12.5 元/米"))
search = SessionSearch(store)
hit = search.search("线束 单价", limit=3)
kv("召回条数", len(hit["hits"]))
kv("出处片段", hit["hits"][0]["snippet"] if hit["hits"] else "-")
chain.append("session_search 召回上周成本对比")

section("2. 本轮把稳定偏好写进有界记忆（MEMORY.md）")
memory = MemoryStore(home)
mem = memory.add("memory", "周报口径：线束单价均为含税价，按华东/华南/华北三区汇总")
kv("记忆写入", dumps(mem))
chain.append("memory 工具写入 MEMORY.md")

section("3. 从成功对话起草 SKILL.md，linter 通过后落盘")
transcript = [
    user("对比方案 A 与方案 B 的线束单价"),
    assistant(None, [tool_call("c1", "calc", '{"expr": "A-B"}')]),
    tool_result("c1", "calc", "差价 12.5"),
    assistant("方案 B 单价比方案 A 低 12.5 元/米"),
]
draft = draft_skill_from_transcript("weekly-report", "周五汇总三区成本周报", transcript)
registry = SkillRegistry(home.skills_dir).scan()
manager = SkillManager(registry)
created = manager.skill_manage("create", "weekly-report", content=draft)
kv("技能落盘", created["status"])
kv("技能索引", registry.index_block())
chain.append("skill_manage 起草并落盘 weekly-report")

section("4. Curator 先备份再巡检：旧版技能进 tar.gz 快照，本次无归档")
from mini_hermes.curator import Curator
curator = Curator(home.skills_dir, stale_after_days=30, archive_after_days=90)
report = curator.run(now=1767225600.0, registry=registry)
kv("备份快照", report.backed_up)
kv("巡检结论", report.summary())
chain.append("Curator 备份并巡检技能")

section("5. 下周 Cron 无历史触发：新 agent 索引命中技能，结果投递到平台")
CLOCK = [1_700_000_000.0]
deliveries: list[tuple[str, str]] = []


def make_agent(job: object = None) -> AIAgent:
    return AIAgent(ScriptedModel("scripted", [{"content": "本周周报已生成：三区成本已汇总。"}]),
                   home=home, config=config)


cron_store = CronStore(home.cron_jobs_path)
scheduler = CronScheduler(cron_store, make_agent=make_agent,
                          deliver=lambda t, o: deliveries.append((t, o)), now=lambda: CLOCK[0])
job = scheduler.add_job(name="weekly-report", schedule="every:168h",
                       prompt="按 weekly-report 技能生成本周成本周报",
                       skills=["weekly-report"], deliver="platform:chat_100")
CLOCK[0] += 7 * 24 * 3600
fires = scheduler.tick()
fresh = scheduler.fires[0]
kv("触发状态", fresh.status)
kv("全新会话历史条数", fresh.history_len)
kv("投递目标", fresh.delivered_to)
kv("投递正文", deliveries[0][1])
chain.append("Cron 无历史触发，索引命中 weekly-report 并投递")

section("6. 跨会话回放链：两次会话 + 一次 cron 的可回放事件序")
for i, step in enumerate(chain, 1):
    kv(f"step {i}", step)

section("结论")
kv("一句话", "学习闭环：检索补记忆 → 记忆写偏好 → 对话起草技能 → Curator 备份修剪 → Cron 无历史复用技能；每一环都落盘可追溯，会话库与轨迹是事后证据")
