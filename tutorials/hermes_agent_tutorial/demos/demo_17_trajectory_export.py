#!/usr/bin/env python3
"""demo_17_trajectory_export.py —— 第 17 章：会话 → ShareGPT 轨迹导出、脱敏与校验。

对应章节：第 17 章（轨迹与训练数据闭环）。
真实源码：agent/trajectory.py:57（redact_trajectory_value）、agent/trajectory.py:93（save_trajectory）、
batch_runner.py。
mini_hermes 模块：trajectory.py。
"""
from __future__ import annotations

import json

from _support import dumps, fresh_dir, kv, section

from mini_hermes import message as M
from mini_hermes.trajectory import (batch_export, redact, save_trajectory, to_sharegpt,
                                   validate_sharegpt)

work = fresh_dir("demo_17_trajectory_export")

messages = [
    M.user("对比方案 A 与方案 B 线束单价，联系人 13812345678，邮箱 buyer@example.com"),
    M.assistant(None, [M.tool_call("c1", "calc", '{"expr": "A-B"}')]),
    M.tool_result("c1", "calc", "差价 12.5，凭据 sk-ABCDEFGH1234567890"),
    M.assistant("方案 B 低 12.5 元/米，password=hunter2 已核对", reasoning="先比单价再看年款口径"),
]

section("1. 脱敏：密钥 / 邮箱 / 手机号 / 口令在导出前打码")
kv("redact 密钥", redact("key=sk-ABCDEFGH1234567890"))
kv("redact 邮箱", redact("buyer@example.com"))
kv("redact 手机", redact("13812345678"))
kv("redact 口令", redact("password=hunter2"))

section("2. 转 ShareGPT：human / gpt / tool 折成文本块")
traj = to_sharegpt(messages, system="You are Hermes.", redact_enabled=True)
kv("from 序列", [c["from"] for c in traj["conversations"]])
for c in traj["conversations"]:
    kv(c["from"], c["value"][:50])
kv("meta", dumps(traj["meta"]))

section("3. 校验：合法回合与两类常见错误")
kv("合法轨迹 errors", validate_sharegpt(traj))
bad_human = {"conversations": [{"from": "human", "value": "第一问"}, {"from": "human", "value": "第二问"},
                              {"from": "gpt", "value": "答复"}]}
kv("连续 human errors", validate_sharegpt(bad_human))
bad_tail = {"conversations": [{"from": "human", "value": "问"}, {"from": "tool", "value": "工具结果"}]}
kv("末条非 gpt errors", validate_sharegpt(bad_tail))

section("4. 落盘：save_trajectory 写入 completed 标记")
out = save_trajectory(traj, work / "traj_001.json", completed=True)
kv("路径", out.name)
loaded = json.loads(out.read_text(encoding="utf-8"))
kv("completed 标记", loaded["meta"]["completed"])
kv("落盘仍含脱敏后文本", "sk-" not in loaded["conversations"][2]["value"])

section("5. 批量导出：batch_runner 等价物，逐条校验并打 task_id")
sessions = [
    messages,
    [M.user("汇总华东区供应商报价"), M.assistant("三家备选已列出")],
]
batch = batch_export(sessions, system="You are Hermes.")
for t in batch:
    kv("batch", dumps({"task_id": t["meta"]["task_id"], "valid": t["meta"]["valid"],
                       "turns": t["meta"]["turns"], "from": [c["from"] for c in t["conversations"]]}))

section("结论")
kv("一句话", "导出前按正则脱敏密钥/邮箱/手机/口令，ShareGPT 回合按 human/gpt/tool 折叠；校验器检查连续角色、首尾回合与非空文本，批量导出逐条打 task_id 与 valid 标记")
