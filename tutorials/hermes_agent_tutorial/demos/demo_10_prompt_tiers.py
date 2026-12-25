#!/usr/bin/env python3
"""demo_10_prompt_tiers.py —— 第 10 章：Prompt 三层组装、会话冻结快照与临时 volatile 层。

对应章节：第 10 章（stable / context / volatile 三层与前缀缓存）、第 26 章（上下文文件与画像注入）。
真实源码：agent/system_prompt.py（stable / context / volatile 三层）、agent/prompt_builder.py
（记忆指引、上下文文件、技能索引）、agent/prompt_caching.py（前缀稳定要求字节不变）。
mini_hermes 模块：prompt.py（PromptBuilder / PromptTiers / FrozenPrompt / VolatileLayer）。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesHome
from mini_hermes.memory import MemoryStore
from mini_hermes.prompt import FrozenPrompt, PromptBuilder, VolatileLayer

work = fresh_dir("demo_10_prompt_tiers")
home = HermesHome(work / "home").ensure()

section("1. PromptBuilder：把各路来源分到 stable / context / volatile 三层")
tiers = PromptBuilder.build(
    identity="You are Hermes, a general-purpose agent.",
    soul="回答先给结论，再给依据。",
    tool_guidance="Use tools when they help; answer directly otherwise.",
    skills_index="- weekly-report: 每周成本报告",
    context_files=[("BOM.md", "线束成本口径：含税单价"), ("NOTES.md", "项目背景：车型成本工程")],
    memory_snapshot="偏好：先结论后依据",
    user_profile="成本工程师，常用 Python",
    date_line="2026-01-01 (demo clock)",
)
kv("三层节签名", dumps(tiers.section_names()))
kv("stable 节数", len(tiers.stable))
kv("context 节数", len(tiers.context))
kv("volatile 节数", len(tiers.volatile))

section("2. render：按 stable → context → volatile 顺序拼接，层内非空才渲染")
rendered = tiers.render()
kv("stable 首段在前", rendered.index("You are Hermes") < rendered.index("BOM.md"))
kv("context 中段在 volatile 前", rendered.index("BOM.md") < rendered.index("MEMORY.md"))
kv("render 全文含日期", "2026-01-01" in rendered)

section("3. FrozenPrompt：一个会话只构建一次，记忆以开始时的冻结快照注入")
store = MemoryStore(home)
store.add("memory", "会话开始时的偏好：先结论后依据")
frozen = FrozenPrompt.from_sources(
    identity="You are Hermes.",
    tool_guidance="Use tools when they help.",
    memory_store=store,
    date_line="2026-01-01 (demo clock)",
)
kv("build_count", frozen.build_count)
kv("stable 不含记忆", "会话开始时的偏好" not in frozen.tiers.render_tier("stable"))
kv("volatile 含记忆快照", "会话开始时的偏好" in frozen.tiers.render_tier("volatile"))

section("4. 会话中途写盘不改变本轮 prompt；压缩边界重建时 stable 字节不变、volatile 重取快照")
stable_before = frozen.tiers.render_tier("stable")
text_before = frozen.text
store.add("memory", "压缩前新增的任务细节：线束选型")
kv("写盘后旧文本仍不含新记忆", "线束选型" not in text_before)
frozen.rebuild_after_compaction(store)
kv("stable 字节一致", stable_before == frozen.tiers.render_tier("stable"))
kv("build_count", frozen.build_count)
kv("volatile 已含新记忆", "线束选型" in frozen.tiers.render_tier("volatile"))
kv("重建后本轮文本已刷新", "线束选型" in frozen.text)

section("5. VolatileLayer：预算警告 / 上下文压力只贴到本轮最后一条 user，不落库不回写")
messages = [{"role": "system", "content": "sys"}, {"role": "user", "content": "汇总本周成本"}]
layer = VolatileLayer(["iteration budget low: 2 left", "context pressure 62%"])
applied = layer.applied(messages)
kv("临时层贴到最后一条 user", "<system-notice>" in applied[-1]["content"])
kv("原始 user 消息未被改写", "<system-notice>" not in messages[-1]["content"])
kv("system 消息不动", applied[0]["content"] == "sys")
kv("无通知时原样返回", VolatileLayer([]).applied(messages) == messages)

section("结论")
kv("一句话", "prompt 分三层：stable 会话期字节稳定以保住上游前缀缓存，context 装项目上下文文件，volatile 装记忆/画像/时间；冻结快照保证会话中途改记忆不污染本轮，临时通知只贴在当前请求上、不进历史")
