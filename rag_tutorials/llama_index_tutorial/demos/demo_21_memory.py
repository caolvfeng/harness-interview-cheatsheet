#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_21_memory.py —— 第 21 章 Memory：缓冲 / 摘要 / 可组合三类记忆

对应章节：第 21 章（RAG 组成 10 · 对话记忆）
真实源码：
  - memory/chat_memory_buffer.py（ChatMemoryBuffer）
  - memory/summary_memory_buffer.py（ChatSummaryMemoryBuffer）
  - memory/composable_memory.py（SimpleComposableMemory）
mini 模块：mini_llamaindex/memory.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_21_memory.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ScriptedLLM, fresh_dir, kv, section  # noqa: E402

from llama_index.core.base.llms.types import ChatMessage  # noqa: E402
from llama_index.core.memory import (  # noqa: E402
    ChatMemoryBuffer,
    ChatSummaryMemoryBuffer,
    SimpleComposableMemory,
)

import mini_llamaindex as mi  # noqa: E402
from mini_llamaindex.llms import tokenize  # noqa: E402

BUFFER_WORDS = ["第一轮用户", "第一轮助手", "第二轮用户", "第二轮助手", "第三轮用户", "第三轮助手"]
SUMMARY_WORDS = ["长对话用户一", "长对话助手一", "长对话用户二", "长对话助手二", "长对话用户三"]
SUMMARY_TEXT = "对话摘要：成本讨论"


def tok(s: str):
    """真实侧 tokenizer_fn 返回可计数的词元序列（真实内部取 len）；与 mini count_tokens 同口径。"""
    return tokenize(s)


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


def role_str(m) -> str:
    role = m.role
    return getattr(role, "value", str(role)).lower()


def msg_pairs(messages) -> list[tuple[str, str]]:
    return [(role_str(m), m.content) for m in messages]


def main() -> None:
    fresh_dir("demo_21")
    results: list[bool] = []

    # ── 1. ChatMemoryBuffer：按 token 预算保留最近消息 ─────────────────────────
    section("1. ChatMemoryBuffer（token_limit=12）")
    real_buffer = ChatMemoryBuffer.from_defaults(token_limit=12, tokenizer_fn=tok)
    for i, w in enumerate(BUFFER_WORDS):
        real_buffer.put(ChatMessage(role="user" if i % 2 == 0 else "assistant", content=w))
    real_kept = real_buffer.get()
    kv("真实侧 保留消息数", len(real_kept))
    kv("真实侧 保留消息", msg_pairs(real_kept))
    kv("真实侧 暴露 last_truncated 属性", hasattr(real_buffer, "last_truncated"))

    mini_buffer = mi.ChatMemoryBuffer(token_limit=12)
    for i, w in enumerate(BUFFER_WORDS):
        mini_buffer.put(mi.ChatMessage(role="user" if i % 2 == 0 else "assistant", content=w))
    mini_kept = mini_buffer.get()
    kv("mini 侧 保留消息数", len(mini_kept))
    kv("mini 侧 保留消息", msg_pairs(mini_kept))
    kv("mini 侧 last_truncated", mini_buffer.last_truncated)

    results.append(check("保留最近消息条数一致", len(real_kept), len(mini_kept)))

    # ── 2. ChatSummaryMemoryBuffer：超限消息压缩成摘要 ────────────────────────
    section("2. ChatSummaryMemoryBuffer（token_limit=12）")
    llm_sum_real = ScriptedLLM(lambda p: SUMMARY_TEXT)
    real_summary = ChatSummaryMemoryBuffer.from_defaults(llm=llm_sum_real, token_limit=12, tokenizer_fn=tok)
    for i, w in enumerate(SUMMARY_WORDS):
        real_summary.put(ChatMessage(role="user" if i % 2 == 0 else "assistant", content=w))
    real_sum_out = real_summary.get()
    kv("真实侧 输出消息数", len(real_sum_out))
    kv("真实侧 输出消息", msg_pairs(real_sum_out))
    kv("真实侧 暴露 included_summary 属性", hasattr(real_summary, "included_summary"))

    llm_sum_mini = mi.ScriptedLLM(lambda p: SUMMARY_TEXT)
    mini_summary = mi.ChatSummaryMemoryBuffer(llm=llm_sum_mini, token_limit=12)
    for i, w in enumerate(SUMMARY_WORDS):
        mini_summary.put(mi.ChatMessage(role="user" if i % 2 == 0 else "assistant", content=w))
    mini_sum_out = mini_summary.get()
    kv("mini 侧 输出消息数", len(mini_sum_out))
    kv("mini 侧 输出消息", msg_pairs(mini_sum_out))
    kv("mini 侧 included_summary", mini_summary.included_summary)

    results.append(check("首条消息角色均为 system 摘要", role_str(real_sum_out[0]), role_str(mini_sum_out[0])))

    # ── 3. SimpleComposableMemory：主记忆 + 次记忆源拼接 ───────────────────────
    section("3. SimpleComposableMemory（主记忆 + 次记忆源）")
    real_primary = ChatMemoryBuffer.from_defaults(token_limit=100, tokenizer_fn=tok)
    real_secondary = ChatMemoryBuffer.from_defaults(token_limit=100, tokenizer_fn=tok)
    real_primary.put(ChatMessage(role="user", content="主记忆消息"))
    real_secondary.put(ChatMessage(role="user", content="次记忆消息"))
    real_comp = SimpleComposableMemory.from_defaults(
        primary_memory=real_primary, secondary_memory_sources=[real_secondary])
    real_comp_out = real_comp.get()
    kv("真实侧 输出消息", msg_pairs(real_comp_out))

    mini_primary = mi.ChatMemoryBuffer(token_limit=100)
    mini_secondary = mi.ChatMemoryBuffer(token_limit=100)
    mini_primary.put(mi.ChatMessage(role="user", content="主记忆消息"))
    mini_secondary.put(mi.ChatMessage(role="user", content="次记忆消息"))
    mini_comp = mi.SimpleComposableMemory(mini_primary, [mini_secondary])
    mini_comp_out = mini_comp.get()
    kv("mini 侧 输出消息", msg_pairs(mini_comp_out))

    real_has_both = any("主记忆消息" in m.content for m in real_comp_out) and \
        any("次记忆消息" in m.content for m in real_comp_out)
    mini_has_both = any("主记忆消息" in m.content for m in mini_comp_out) and \
        any("次记忆消息" in m.content for m in mini_comp_out)
    results.append(check("两侧都同时包含主/次记忆内容", real_has_both, mini_has_both))

    # ── 4. 对照小结 ───────────────────────────────────────────────────────────
    section("4. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "摘要缓冲保留条数不同：真实侧摘要消息后仍保留最新一条用户消息；mini 预算紧张时只保留摘要消息，"
                      "且摘要内容带 `Summary: ` 前缀；真实侧无此前缀、无 included_summary 属性。")
    kv("已知差异 2", "可组合记忆拼接方式不同：真实侧把次记忆格式化成一条 system 消息（带 intro/outro 模板）"
                      "再挂主记忆；mini 直接把次记忆消息列表拼在主记忆之前。")
    kv("已知差异 3", "写入范围不同：真实侧 put 同时写主记忆与所有次记忆源；mini 只写主记忆。")


if __name__ == "__main__":
    main()
