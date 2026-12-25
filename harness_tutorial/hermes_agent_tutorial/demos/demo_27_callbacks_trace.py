#!/usr/bin/env python3
"""demo_27_callbacks_trace.py —— 第 27 章：8 类回调、事件流回放与排障定位。

对应章节：第 27 章（回调、可观测与排障）。
真实源码：run_agent.py:253-266（tool_progress / tool_start / tool_complete / thinking / reasoning /
clarify / step / stream_delta / tool_gen / status 等回调形参）、agent/display.py。
mini_hermes 模块：callbacks.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, ScriptedModel
from mini_hermes.callbacks import CALLBACK_KINDS, CallbackBus
from mini_hermes.loop import AIAgent
from mini_hermes.message import tool_call
from mini_hermes.registry import ToolRegistry

work = fresh_dir("demo_27_callbacks_trace")
home = HermesHome(work / "home").ensure()

section("1. 八类回调：各自在生命周期的哪一点触发")
for kind in CALLBACK_KINDS:
    kv(kind, "已注册可订阅")

section("2. 跑一轮带工具调用的回合，录制完整回调时间线")
registry = ToolRegistry()
registry.register("notes", description="记笔记", handler=lambda note="": f"saved: {note}")
bus = CallbackBus()
seen: dict[str, int] = {k: 0 for k in CALLBACK_KINDS}
for kind in CALLBACK_KINDS:
    bus.on(kind, lambda payload, k=kind: seen.__setitem__(k, seen[k] + 1))

model = ScriptedModel("scripted", [
    {"tool_calls": [tool_call("c1", "notes", {"note": "线束含税单价 12.4 元/米"})]},
    {"content": "已记录。", "reasoning": "先核对笔记口径再落盘"},
])
agent = AIAgent(model, home=home, config=HermesConfig(), registry=registry, callbacks=bus)
agent.chat("记一下本周线束单价")

kv("事件时间线", dumps(bus.timeline()))
kv("按类计数", dumps(seen))

section("3. 推理内容走 reasoning 回调，不占 content")
reasoning_events = bus.of_kind("reasoning")
kv("reasoning 条数", len(reasoning_events))
kv("推理片段", reasoning_events[0]["payload"]["chars"] if reasoning_events else 0)

section("4. 排障定位：四类卡点分别看哪类回调")
diagnosis = [
    ("API 等待", "thinking（开始思考）后长时间无 stream_delta"),
    ("工具执行", "tool_generated 之后 tool_progress 迟迟不回"),
    ("上下文压缩", "status 回调记录 compact / 压缩摘要"),
    ("审批阻塞", "tool_progress 缺失，审批 hook 未放行终端命令"),
]
for point, clue in diagnosis:
    kv(point, clue)

section("5. 状态回调：中断 / 预算 / 回退等会话级状态也走同一总线")
bus.emit("status", {"event": "interrupted"}, advance_ms=1)
kv("status 回放", dumps(bus.of_kind("status")))
kv("总线事件总数", len(bus.events))

section("结论")
kv("一句话", "回调按 8 类归并并保留一份可回放事件流；排障时按 thinking→tool_generated→tool_progress→stream_delta 的顺序定位卡点，会话级状态走 status 通道")
