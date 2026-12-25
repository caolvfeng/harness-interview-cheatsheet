#!/usr/bin/env python3
"""demo_16_memory_provider.py —— 第 16 章：外部记忆提供者与用户建模，内置记忆并行、提供者单选。

对应章节：第 16 章（外部记忆提供者与用户建模）。
真实源码：agent/memory_provider.py:131（MemoryProvider ABC）、agent/memory_manager.py:205（MemoryManager）、
agent/context_engine/contract.py:182。
mini_hermes 模块：memory.py、plugins.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesHome
from mini_hermes.memory import KeywordMemoryProvider, MemoryManager, MemoryStore
from mini_hermes.plugins import PluginConflictError, PluginContext, PluginManager

work = fresh_dir("demo_16_memory_provider")
home = HermesHome(work / "home").ensure()
store = MemoryStore(home, memory_char_limit=200, user_char_limit=120)
store.add("memory", "用户偏好：回答先给结论")

section("1. 内置记忆 + 一个外部知识笔记提供者并行注入")
manager = MemoryManager(store)
notes = KeywordMemoryProvider(name="notes", notes={
    "线束选型": "含税单价口径：按米计价，含 13% 增值税",
    "供应商报价": "华东区三家备选供应商清单见历史会话",
})
manager.add_provider(notes)
kv("system_prompt 构建", manager.build_system_prompt())
kv("提供者数量", len(manager.providers))

section("2. 按需召回：prefetch 只在请求 volatile 层注入，不落库")
recall = manager.prefetch_all("线束选型 对比方案", session_id="s_demo")
kv("recall", recall)
kv("last_recall 已留存", manager.last_recall == recall)
kv("提供者收到的查询", notes.queries)

section("3. 轮末同步：用户/助手回合回写外部提供者")
manager.sync_all("线束选型怎么对比", "方案 B 单价更低", session_id="s_demo")
kv("synced 回合", dumps(notes.synced))

section("4. 单选约束：第二个外部提供者被拒绝，内置记忆仍并行工作")
second = KeywordMemoryProvider(name="wiki", notes={"电池": "热管理口径"})
try:
    manager.add_provider(second)
    kv("第二个提供者", "未拒绝（异常）")
except Exception as exc:
    kv("第二个提供者被拒", type(exc).__name__ + ": " + str(exc)[:50])
kv("激活提供者", [p.name for p in manager.providers])

section("5. 插件上下文：记忆提供者是单选，上下文引擎也是单选")
pmgr = PluginManager(home)
ctx_a = PluginContext("plugin-a", pmgr)
ctx_a.select_memory_provider(KeywordMemoryProvider(name="notes"))
kv("plugin-a 选定", pmgr.selected_provider[1])
ctx_b = PluginContext("plugin-b", pmgr)
try:
    ctx_b.select_memory_provider(KeywordMemoryProvider(name="wiki"))
    kv("plugin-b 再选", "未冲突（异常）")
except PluginConflictError as exc:
    kv("plugin-b 再选冲突", str(exc)[:50])
kv("最终选定提供者", pmgr.selected_provider[1])

section("6. 提供者能力面：ABC 钩子默认实现")
kv("is_available", notes.is_available())
kv("tool_schemas 为空", notes.get_tool_schemas() == [])
notes.initialize("s_demo")
notes.on_turn_start(1, "线束问题")
notes.shutdown()

section("结论")
kv("一句话", "内置 MEMORY.md/USER.md 与最多一个外部提供者并行注入 volatile 层；提供者按关键词召回、轮末同步，多选在 MemoryManager 与插件上下文两处都被拒绝")
