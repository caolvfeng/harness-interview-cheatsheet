#!/usr/bin/env python3
"""demo_24_cron_job.py —— 第 24 章：Cron 一等公民：JSON 任务、全新无历史 agent 与投递。

对应章节：第 24 章（Cron：一等公民的 agent 任务）。
真实源码：cron/jobs.py、cron/scheduler.py、cron/job_definition.py、cron/occurrences.py、
gateway/cron_fire.py。
mini_hermes 模块：cron.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, ScriptedModel
from mini_hermes.cron import CronScheduler, CronStore, inject_skills_prompt
from mini_hermes.loop import AIAgent

work = fresh_dir("demo_24_cron_job")
home = HermesHome(work / "home").ensure()
config = HermesConfig()
CLOCK = [1_700_000_000.0]          # 固定假时钟（epoch 秒）
deliveries: list[tuple[str, str]] = []


def make_agent(job: object) -> AIAgent:
    return AIAgent(ScriptedModel("scripted", [{"content": "周报已生成：三区成本已汇总。"}]),
                   home=home, config=config)


store = CronStore(home.cron_jobs_path)
scheduler = CronScheduler(store, make_agent=make_agent,
                          deliver=lambda target, text: deliveries.append((target, text)),
                          now=lambda: CLOCK[0])

section("1. 任务定义是声明式 JSON：调度、prompt、技能、投递目标都落盘")
job = scheduler.add_job(name="weekly-report", schedule="every:30m",
                       prompt="生成本周成本周报", skills=["weekly-report"],
                       deliver="platform:chat_100")
kv("任务字段", dumps(job.to_dict()))
kv("jobs.json 已落盘", home.cron_jobs_path.is_file())
reloaded = CronStore(home.cron_jobs_path)
kv("重载后任务数", len(reloaded.jobs))

section("2. 假时钟驱动：未到点不触发，到点触发一次，next_run 顺延")
kv("初始 next_run", job.next_run)
kv("未到点 tick 触发数", len(scheduler.tick()))
CLOCK[0] += 1800                  # 推进 30 分钟
fires = scheduler.tick()
kv("首次触发数", len(fires))
f = fires[0]
kv("首次触发", dumps({"name": f.name, "status": f.status, "history_len": f.history_len,
                      "iterations": f.iterations, "delivered_to": f.delivered_to,
                      "next_run": f.next_run}))
kv("本轮投递记录", dumps(deliveries))
kv("仍未到点，第二次 tick 触发数", len(scheduler.tick()))
CLOCK[0] += 1800
second = scheduler.tick()
kv("第二次到点触发数", len(second))
kv("第二次触发 next_run", second[0].next_run)

section("3. 技能注入：技能正文包成只读参考块塞在任务 prompt 前")
skill_body = "## When to use\n周五汇总三区成本。\n## Steps\n1. 先汇总华东、华南、华北。"
injected = inject_skills_prompt([("weekly-report", skill_body)], "生成本周成本周报")
kv("注入后 prompt 含技能块", "<skill name=\"weekly-report\">" in injected)
kv("注入后 prompt 尾行", injected.strip().splitlines()[-1])

section("4. 每次触发都是全新无历史 agent：不沿用上一轮对话")
sessions = [f.session_id for f in scheduler.fires]
kv("两次触发会话不同", sessions[0] != sessions[1])
kv("各轮历史条数（1 user + 1 assistant）", [f.history_len for f in scheduler.fires])

section("5. 失败边界：模型异常时状态记 error，不抛出调度循环")
def _boom(_request: object) -> object:
    raise RuntimeError("cron 后端崩溃")


def broken_agent(job: object = None) -> AIAgent:
    return AIAgent(ScriptedModel("scripted", [_boom]), home=home, config=config)

broken_store = CronStore(work / "cron" / "broken.json")
broken = CronScheduler(broken_store, make_agent=broken_agent, now=lambda: CLOCK[0])
bad_job = broken.add_job(name="broken-report", schedule="every:10m", prompt="跑失败任务")
CLOCK[0] += 600
bad_fires = broken.tick()
kv("失败触发状态", bad_fires[0].status)
kv("失败输出前缀", bad_fires[0].output[:40])

section("结论")
kv("一句话", "Cron 任务以 JSON 声明式落盘；每次触发新建无历史 AIAgent、按名注入技能、结果投递到任意目标，失败记 error 而不拖垮调度器；它定时跑的是完整 agent 回合，不是 shell 命令")
