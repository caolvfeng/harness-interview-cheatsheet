#!/usr/bin/env python3
"""demo_12_bounded_memory.py —— 第 12 章：有界记忆 MEMORY.md / USER.md，四动作与超限拒绝。

对应章节：第 12 章（有界记忆：MEMORY.md 与 USER.md）。
真实源码：tools/memory_tool_store.py:269,280（MemoryStore，2200/1375）、tools/memory_tool.py:223（memory_tool）、
hermes_cli/config_defaults.py:1256-1257。
mini_hermes 模块：memory.py。
"""
from __future__ import annotations

import json

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesHome
from mini_hermes.memory import MemoryStore, memory_tool

work = fresh_dir("demo_12_bounded_memory")
home = HermesHome(work / "home").ensure()
store = MemoryStore(home, memory_char_limit=40, user_char_limit=40)

section("1. add：条目去重、§ 分隔符拒绝、写入即落盘")
r1 = store.add("memory", "用户偏好：回答先给结论")
kv("add #1", dumps(r1))
r2 = store.add("memory", "常用 Python；线束成本表")
kv("add #2", dumps(r2))
kv("usage(memory)", store.usage("memory"))
dup = store.add("memory", "用户偏好：回答先给结论")
kv("重复条目拒绝", dumps(dup))
bad_sep = store.add("memory", "条目内出现 § 分隔符")
kv("§ 拒绝", dumps(bad_sep))

section("2. replace：整条替换，old_text 需唯一匹配")
rep = store.replace("memory", "常用 Python", "常用 Python；线束汇总表")
kv("replace", dumps(rep))
miss = store.replace("memory", "不存在的子串", "新内容")
kv("未匹配拒绝", dumps(miss))

section("3. patch：条目内子串替换，不重写整条")
patch = store.patch("memory", "线束", "BOM")
kv("patch", dumps(patch))
kv("当前条目", dumps(store.entries["memory"]))

section("4. 超限拒绝：不静默丢弃，原内容完整保留")
over = store.add("memory", "补充：每周五汇总华东华南华北三区成本")
kv("超限 add", dumps(over))
kv("超限后条目未变", dumps(store.entries["memory"]))
kv("usage 仍为", store.usage("memory"))

section("5. USER.md：用户画像独立上限，互不挤占")
u1 = store.add("user", "成本工程师，车型成本工程部")
kv("add user", dumps(u1))
u_over = store.add("user", "熟悉线束选型、材料选型、供应商报价分析与成本预测全流程")
kv("user 超限拒绝", dumps(u_over))

section("6. memory 工具封装：模型只见到 JSON 结果，没有 read 动作")
tool_add = memory_tool(store, action="add", target="user", content="关注线束选型口径")
kv("tool add", tool_add)
tool_patch = memory_tool(store, action="patch", target="user", old_text="车型成本工程部", new_text="成本工程部")
kv("tool patch user", tool_patch)
tool_bad = memory_tool(store, action="fly", target="memory")
kv("未知动作", tool_bad)

section("7.  volatile 层快照：系统 prompt 注入的就是这份渲染结果")
kv("MEMORY.md 快照", dumps(store.render_target("memory")))
kv("USER.md 快照", dumps(store.render_target("user")))
kv("磁盘 MEMORY.md 存在", home.memory_path.is_file())

section("8. remove：按唯一子串删除条目")
rm = store.remove("memory", "BOM汇总表")
kv("remove", dumps(rm))
kv("删除后条目", dumps(store.entries["memory"]))

section("结论")
kv("一句话", "两份文件各有字符上限，超限直接拒绝并保留原文；add/replace/patch/remove 都走同一提交校验，记忆内容以会话开始时的快照注入 volatile 层")
