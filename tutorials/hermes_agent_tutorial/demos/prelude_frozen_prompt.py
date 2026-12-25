#!/usr/bin/env python3
"""prelude_frozen_prompt.py —— 前置课 0.2：一会话一冻结的系统 prompt，中途改记忆不生效。

对应：agent/system_prompt.py（三层拼接）、agent/prompt_builder.py（记忆注入）、
agent/prompt_caching.py（前缀缓存要求字节稳定）。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import FrozenPrompt, HermesConfig, HermesHome, MemoryStore

work = fresh_dir("prelude_frozen_prompt")
home = HermesHome(work / "home").ensure()
home.memory_path.write_text("用户偏好：回答先给结论", encoding="utf-8")
home.user_path.write_text("用户：成本工程师，常用 Python", encoding="utf-8")

store = MemoryStore(home)

section("1. 会话 A 开始时冻结 prompt")
frozen = FrozenPrompt.from_sources(
    identity="You are Hermes.",
    tool_guidance="Use tools when they help.",
    skills_index="- weekly-report: 每周成本报告",
    memory_store=store,
)
kv("tiers", dumps(frozen.tiers.section_names()))
kv("build_count", frozen.build_count)
kv("prompt_chars", len(frozen.text))
kv("stable 含记忆?", "用户偏好" in frozen.tiers.render_tier("stable"))
kv("volatile 含记忆?", "用户偏好" in frozen.tiers.render_tier("volatile"))

section("2. 会话进行中改写 MEMORY.md（memory 工具写盘）")
res = store.add("memory", "用户偏好：回答先给结论，再给依据")
kv("store.add", dumps({"success": res["success"], "usage": res["usage"]}))
kv("磁盘文件已变", home.memory_path.read_text(encoding="utf-8"))
kv("本轮 frozen.text 仍是旧快照", "再给依据" not in frozen.text)
kv("build_count 未变", frozen.build_count)

section("3. 下一会话（新建 FrozenPrompt）才看到新记忆")
next_session = FrozenPrompt.from_sources(identity="You are Hermes.", memory_store=store)
kv("新会话 volatile 含新记忆", "再给依据" in next_session.text)
kv("旧会话文本与新会话文本是否相同", frozen.text == next_session.text)

section("4. 压缩后重建：stable 层必须逐字节不变（否则前缀缓存失效）")
stable_before = frozen.tiers.render_tier("stable")
pressure = store.add("memory", "一次性任务细节：今天先看 demo_01")
frozen.rebuild_after_compaction(store)
stable_after = frozen.tiers.render_tier("stable")
kv("stable 字节一致", stable_before == stable_after)
kv("build_count", frozen.build_count)
kv("volatile 已刷新（含新记忆）", "今天先看 demo_01" in frozen.text)

section("结论")
kv("一句话", "记忆是 volatile 层的会话快照：会话中写盘只影响下一会话或压缩边界后的重建；stable 层字节稳定以保住缓存前缀")