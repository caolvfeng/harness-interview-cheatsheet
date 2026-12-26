#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_22_chat_engines.py —— 第 22 章 ChatEngine 家族：Simple / Condense / Context

对应章节：第 22 章（RAG 组成 10 · 对话引擎）
真实源码：
  - chat_engine/simple.py（SimpleChatEngine）
  - chat_engine/condense_question.py（CondenseQuestionChatEngine）
  - chat_engine/context.py（ContextChatEngine）
mini 模块：mini_llamaindex/chat_engine.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_22_chat_engines.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import COST_CORPUS, DeterministicEmbedding, ScriptedLLM, fresh_dir, kv, section  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.chat_engine import (  # noqa: E402
    CondenseQuestionChatEngine,
    ContextChatEngine,
    SimpleChatEngine,
)
from llama_index.core.schema import Document  # noqa: E402

import mini_llamaindex as mi  # noqa: E402


def real_docs() -> list[Document]:
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def mini_docs() -> list[mi.Document]:
    return [mi.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


def handler(prompt: str) -> str:
    if "Standalone" in prompt or "standalone" in prompt:
        return "独立问题：铜价如何影响线束成本"
    return "助手回答"


def main() -> None:
    fresh_dir("demo_22")
    results: list[bool] = []

    idx_real = VectorStoreIndex.from_documents(real_docs(), embed_model=DeterministicEmbedding(16))
    idx_mini = mi.VectorStoreIndex.from_documents(mini_docs(), embed_model=mi.MockEmbedding(16))

    # ── 1. SimpleChatEngine：纯对话，历史逐轮累积 ─────────────────────────────
    section("1. SimpleChatEngine（两轮）")
    llm_s_real = ScriptedLLM(handler)
    Settings.llm = llm_s_real
    simple_real = SimpleChatEngine.from_defaults(llm=llm_s_real, system_prompt="You are a helpful assistant.")
    r1_real = simple_real.chat("第一轮：线束成本怎么看")
    calls1_real = len(llm_s_real.calls)
    r2_real = simple_real.chat("第二轮：那材料呢")
    calls2_real = len(llm_s_real.calls)
    kv("真实侧 第一轮回答", repr(r1_real.response))
    kv("真实侧 第一轮累计 LLM 调用", calls1_real)
    kv("真实侧 第二轮回答 / 累计调用", repr(r2_real.response))
    kv("真实侧 第二轮累计 LLM 调用", calls2_real)
    kv("真实侧 历史消息数", len(simple_real.chat_history))

    llm_s_mini = mi.ScriptedLLM(handler)
    mi.Settings.llm = llm_s_mini
    simple_mini = mi.SimpleChatEngine(llm=llm_s_mini, system_prompt="You are a helpful assistant.")
    s1_mini = simple_mini.chat("第一轮：线束成本怎么看")
    calls1_mini = len(llm_s_mini.calls)
    s2_mini = simple_mini.chat("第二轮：那材料呢")
    calls2_mini = len(llm_s_mini.calls)
    kv("mini 侧 第一轮回答 / 累计调用", repr(s1_mini.response))
    kv("mini 侧 第一轮累计 LLM 调用", calls1_mini)
    kv("mini 侧 第二轮回答 / 累计调用", repr(s2_mini.response))
    kv("mini 侧 第二轮累计 LLM 调用", calls2_mini)
    kv("mini 侧 历史消息数", len(simple_mini.memory.get_all()))

    results.append(check("Simple 第二轮累计调用次数一致", calls2_real, calls2_mini))
    results.append(check("Simple 历史消息数一致", len(simple_real.chat_history), len(simple_mini.memory.get_all())))

    # ── 2. CondenseQuestionChatEngine：先压缩独立问题再检索回答 ────────────────
    section("2. CondenseQuestionChatEngine（两轮）")
    llm_c_real = ScriptedLLM(handler)
    Settings.llm = llm_c_real
    qe_real = idx_real.as_query_engine(similarity_top_k=2)
    cond_real = CondenseQuestionChatEngine.from_defaults(query_engine=qe_real, llm=llm_c_real)
    c1_real = cond_real.chat("第一轮：铜价")
    c1_calls_real = len(llm_c_real.calls)
    c2_real = cond_real.chat("第二轮：它对线束的影响")
    c2_calls_real = len(llm_c_real.calls)
    kv("真实侧 第一轮回答 / 累计调用", repr(c1_real.response))
    kv("真实侧 第一轮累计 LLM 调用", c1_calls_real)
    kv("真实侧 第二轮回答 / 累计调用", repr(c2_real.response))
    kv("真实侧 第二轮累计 LLM 调用", c2_calls_real)
    real_meta = getattr(c2_real, "metadata", None) or {}
    kv("真实侧 暴露 condensed_question 字段", "condensed_question" in real_meta)

    llm_c_mini = mi.ScriptedLLM(handler)
    mi.Settings.llm = llm_c_mini
    qe_mini = idx_mini.as_query_engine(similarity_top_k=2)
    cond_mini = mi.CondenseQuestionChatEngine(
        query_engine=qe_mini, memory=mi.ChatMemoryBuffer(), llm=llm_c_mini)
    c1_mini = cond_mini.chat("第一轮：铜价")
    c1_calls_mini = len(llm_c_mini.calls)
    c2_mini = cond_mini.chat("第二轮：它对线束的影响")
    c2_calls_mini = len(llm_c_mini.calls)
    kv("mini 侧 第一轮回答 / 累计调用", repr(c1_mini.response))
    kv("mini 侧 第一轮累计 LLM 调用", c1_calls_mini)
    kv("mini 侧 第二轮回答 / 累计调用", repr(c2_mini.response))
    kv("mini 侧 第二轮累计 LLM 调用", c2_calls_mini)
    kv("mini 侧 condensed_question", c2_mini.metadata.get("condensed_question"))

    results.append(check("Condense 第一轮累计调用次数一致", c1_calls_real, c1_calls_mini))
    results.append(check("Condense 第二轮累计调用次数一致", c2_calls_real, c2_calls_mini))

    # ── 3. ContextChatEngine：每轮先检索上下文再拼 system ─────────────────────
    section("3. ContextChatEngine（两轮）")
    llm_x_real = ScriptedLLM(handler)
    Settings.llm = llm_x_real
    ctx_real = ContextChatEngine.from_defaults(
        retriever=idx_real.as_retriever(similarity_top_k=2), llm=llm_x_real)
    x1_real = ctx_real.chat("线束 铜价")
    x1_calls_real = len(llm_x_real.calls)
    x2_real = ctx_real.chat("材料 铝合金")
    x2_calls_real = len(llm_x_real.calls)
    kv("真实侧 第一轮回答 / source_nodes / 累计调用",
       f"{x1_real.response!r} / {len(x1_real.source_nodes)} / {x1_calls_real}")
    kv("真实侧 第二轮回答 / source_nodes / 累计调用",
       f"{x2_real.response!r} / {len(x2_real.source_nodes)} / {x2_calls_real}")

    llm_x_mini = mi.ScriptedLLM(handler)
    mi.Settings.llm = llm_x_mini
    ctx_mini = mi.ContextChatEngine(
        retriever=idx_mini.as_retriever(similarity_top_k=2), llm=llm_x_mini)
    x1_mini = ctx_mini.chat("线束 铜价")
    x1_calls_mini = len(llm_x_mini.calls)
    x2_mini = ctx_mini.chat("材料 铝合金")
    x2_calls_mini = len(llm_x_mini.calls)
    kv("mini 侧 第一轮回答 / source_nodes / 累计调用",
       f"{x1_mini.response!r} / {len(x1_mini.source_nodes)} / {x1_calls_mini}")
    kv("mini 侧 第二轮回答 / source_nodes / 累计调用",
       f"{x2_mini.response!r} / {len(x2_mini.source_nodes)} / {x2_calls_mini}")

    results.append(check("Context 第一轮 source_nodes 数一致", len(x1_real.source_nodes), len(x1_mini.source_nodes)))
    results.append(check("Context 第二轮累计调用次数一致", x2_calls_real, x2_calls_mini))

    # ── 4. 对照小结 ───────────────────────────────────────────────────────────
    section("4. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "condensed_question 暴露方式不同：mini 把压缩后的独立问题写进 Response.metadata；"
                      "真实侧 AgentChatResponse 不暴露该字段，压缩问题只留在内部日志/记忆链路。")
    kv("已知差异 2", "真实侧引擎返回 AgentChatResponse（带 chat_history / sources 等结构）；"
                      "mini 返回 Response(response, source_nodes, metadata) 轻量结构。")
    kv("已知差异 3", "真实侧支持流式 chat、chat_mode 与 CondensePlusContext 组合；mini 只实现同步单轮 chat()。")


if __name__ == "__main__":
    main()
