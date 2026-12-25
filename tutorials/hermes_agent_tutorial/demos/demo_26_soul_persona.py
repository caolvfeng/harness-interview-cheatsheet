#!/usr/bin/env python3
"""demo_26_soul_persona.py —— 第 26 章：SOUL.md、上下文文件边界与多平台表达。

对应章节：第 26 章（SOUL.md、上下文文件与多平台表达）。
真实源码：agent/prompt_builder.py:138,166,830（_find_git_root / _find_hermes_md / 上下文文件扫描）、
agent/system_prompt.py（_identity_parts 里的 SOUL.md）、agent/display.py（事件 → CLI / 聊天两套渲染）。
mini_hermes 模块：persona.py、prompt.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes.persona import FILE_BOUNDARIES, PersonaBundle, load_context_files
from mini_hermes.prompt import PromptTiers

work = fresh_dir("demo_26_soul_persona")

section("1. 五份“会变的文件”边界表：谁写、何时变、进哪一层、是否打破缓存前缀")
for row in FILE_BOUNDARIES:
    kv(row["file"], dumps(row))

section("2. 上下文文件收集：向上到 git 根，.hermes.md 优先于同目录 AGENTS.md")
proj = work / "proj"
(proj / "sub").mkdir(parents=True)
(proj / ".git").mkdir()  # 模拟 git 根：向上收集到 proj 为止
(proj / "AGENTS.md").write_text("仓库约定：提交前跑通测试。", encoding="utf-8")
(proj / "sub" / "AGENTS.md").write_text("子目录 AGENTS：代码注释用中文。", encoding="utf-8")
(proj / "sub" / ".hermes.md").write_text("项目专属规则：周报先给结论再给依据。", encoding="utf-8")
context_files = load_context_files(proj / "sub")
kv("收集到的文件", dumps([name for name, _ in context_files]))
kv("内层 .hermes.md 覆盖同目录 AGENTS.md", all(name != "AGENTS.md" or "仓库约定" in body
                                                for name, body in context_files))

section("3. PersonaBundle：SOUL 进 stable 层，上下文文件进 context 层")
tiers = PromptTiers(stable=["You are Hermes."], context=[], volatile=[])
bundle = PersonaBundle(soul="回答先给结论；遇到成本数字先核对口径。", context_files=context_files)
bundle.apply(tiers)
kv("stable 层签名", tiers.section_names()["stable"])
kv("context 层签名", tiers.section_names()["context"])
kv("volatile 层为空（记忆/画像走会话快照）", tiers.section_names()["volatile"] == [])

section("4. 多平台表达：同一回合事件，CLI 与聊天两套渲染器")
event = {"kind": "tool_progress", "tool": "terminal", "chars": 120, "ok": True}


def render_cli(ev: dict[str, object]) -> str:
    return f"[hermes] ▸ {ev['tool']} · {ev['chars']} 字符"


def render_chat(ev: dict[str, object]) -> str:
    return f"已执行工具 {ev['tool']}，返回 {ev['chars']} 字符结果。"


kv("CLI 渲染", render_cli(event))
kv("聊天渲染", render_chat(event))

section("5. 边界对照：stable 字节稳定，context 随仓库提交变，volatile 每会话刷新")
kv("SOUL.md 层", "stable（会话中冻结）")
kv("AGENTS.md / .hermes.md 层", "context（会话开始读一次）")
kv("MEMORY.md / USER.md 层", "volatile（会话开始快照）")

section("结论")
kv("一句话", "身份与个性进 stable 保前缀缓存，仓库约定进 context 随提交刷新，记忆画像进 volatile 按会话取快照；平台差异止于入口与展示层，内核 persona 不感知 CLI 还是聊天")
