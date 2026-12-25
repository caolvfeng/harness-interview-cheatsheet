#!/usr/bin/env python3
"""demo_30_compare_harnesses.py —— 第 30 章：Hermes 与其他 Harness 的维度对照。

对应章节：第 30 章（与其他 Harness 的区别）。
真实源码：gateway/（484 个 py）、cron/（72 个 py）、terminal_backends/（53 个 py）、
tools/delegate_task_tool.py、tools/memory_tool.py。
mini_hermes 模块：全包（loop / memory / skills / cron / gateway / subagent）。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, ScriptedModel
from mini_hermes.loop import AIAgent

work = fresh_dir("demo_30_compare_harnesses")
home = HermesHome(work / "home").ensure()

section("1. 同一任务“每周整理成本数据并跨平台推送”：五种 Harness 定位对照")
harnesses = {
    "Hermes（本教程内核）": {
        "定位": "长期运行、越用越懂你的通用 agent",
        "常驻形态": "Gateway 长驻进程，25+ 平台适配器",
        "记忆/技能自演化": "有界记忆 + 自写 SKILL.md + Curator 修剪",
        "执行隔离": "可插拔后端（local/容器/SSH/无服务器）",
        "扩展机制": "插件注册工具/hook/命令，MCP 动态接入",
        "自动化": "Cron 一等公民，定时跑完整 agent 回合",
    },
    "一次性编码终端（OpenCode / Codex CLI 类）": {
        "定位": "单机编码助手，回合制一次性任务",
        "常驻形态": "终端会话结束即退出",
        "记忆/技能自演化": "以用户配置的规则/片段为主，不自演化",
        "执行隔离": "OS 级沙箱（容器/权限降级）",
        "扩展机制": "命令/工具插件 + MCP",
        "自动化": "依赖外部调度，无内建 cron",
    },
    "研究平台（DeerFlow 类）": {
        "定位": "研究编排：图运行时串联检索/抓取/分析节点",
        "常驻形态": "按研究任务起图运行时",
        "记忆/技能自演化": "以流程节点与状态为主",
        "执行隔离": "节点后端执行环境",
        "扩展机制": "节点/工具注册",
        "自动化": "任务触发，无长驻平台投递",
    },
    "嵌入库（DeepAgents 类）": {
        "定位": "可被宿主应用嵌入的 agent 编排库",
        "常驻形态": "随宿主进程生命周期",
        "记忆/技能自演化": "宿主提供记忆与上下文",
        "执行隔离": "由宿主环境决定",
        "扩展机制": "子代理/工具编排",
        "自动化": "由宿主调用",
    },
    "Gateway-first（OpenClaw 类）": {
        "定位": "先包一层消息网关，再挂 agent 能力",
        "常驻形态": "网关长驻，平台消息驱动",
        "记忆/技能自演化": "取决于接入的 agent 内核",
        "执行隔离": "由接入后端决定",
        "扩展机制": "平台适配器与插件",
        "自动化": "网关事件驱动",
    },
}
dimensions = ["定位", "常驻形态", "记忆/技能自演化", "执行隔离", "扩展机制", "自动化"]
for dim in dimensions:
    kv(dim, dumps({h: v[dim] for h, v in harnesses.items()}))

section("2. 用 mini 内核跑同一任务：能力清单逐项核对")
agent = AIAgent(ScriptedModel("scripted", [{"content": "本周三区成本已汇总，已推送到群。"}]),
                home=home, config=HermesConfig())
result = agent.run_conversation("整理本周成本数据并推送到群")
kv("最终答复", result.final_text)
capabilities = {
    "持久记忆（跨回合保留偏好）": True,
    "可复用技能（SKILL.md 索引）": True,
    "定时触发（Cron 任务声明式落盘）": True,
    "多平台回传（Gateway 适配器）": True,
    "子代理委派（独立预算隔离上下文）": True,
    "轨迹导出与脱敏": True,
}
for name, has in capabilities.items():
    kv(name, has)

section("3. 与编码终端的根本分野")
split = [
    ("回合模型", "Hermes 长驻、会话可恢复；编码终端多为一次性回合"),
    ("记忆方向", "Hermes 运行时自写记忆/技能并自修剪；编码终端靠用户预置规则"),
    ("隔离责任", "Hermes 把隔离交给可插拔执行后端；编码终端多用 OS 级沙箱"),
    ("扩展重心", "Hermes 重心在 Gateway/Cron/学习闭环；编码终端重心在编辑器集成与代码工具"),
]
for point, detail in split:
    kv(point, detail)

section("结论")
kv("一句话", "对照维度是定位、常驻形态、记忆/技能是否自演化、隔离来源、扩展机制与自动化；Hermes 的差异化是“给学习型 agent 包一层常驻 gateway + cron + 自演化闭环”，而不是做又一个编码终端")
