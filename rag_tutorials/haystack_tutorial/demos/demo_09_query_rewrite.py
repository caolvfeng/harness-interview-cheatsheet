#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_09_query_rewrite.py —— 第 9 章 查询改写：PromptBuilder + MockChatGenerator 改写再检索

对应章节：第 9 章（Query Rewriting）
真实源码：haystack/components/builders/prompt_builder.py、chat_prompt_builder.py、
         haystack/components/generators/chat/mock.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_09_query_rewrite.py

说明：Haystack 3.6.0 没有内置「查询改写」组件；改写是 Harness 层用 PromptBuilder + 生成器 拼出来的一个步骤。
本 demo 用确定性 response_fn 模拟 LLM 改写，再用 BM25 对比改写前后的召回，真实侧只对照 PromptBuilder 与检索。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    ChatMessage, ChatPromptBuilder, InMemoryBM25Retriever, MockChatGenerator, PromptBuilder,
)

ORIGINAL = "上个月那个东西涨了多少"
REWRITE_TEMPLATE = "用户问题：{{ query }}\n会话历史：{{ history }}\n请把问题改写成 3-6 个检索关键词，只输出关键词："


def fake_llm_rewrite(messages: list[ChatMessage]) -> str:
    """确定性「LLM」：把口语化问题改写为含同义词与核心术语的关键词串。"""
    text = "\n".join(m.text or "" for m in messages)
    if "涨" in text:
        return "铜价 涨幅 线束 季度调价 报价"
    if "物流" in text:
        return "物流 包装 仓储 费用 结算"
    return "铜价 线束 报价"


def main() -> None:
    store, _ = build_mini_store(dim=16)
    bm25 = InMemoryBM25Retriever(document_store=store, top_k=3, scale_score=True)

    section("1. 改写前：直接用口语化问题检索")
    before = bm25.run(query=ORIGINAL)["documents"]
    kv("原 query", ORIGINAL)
    kv("BM25 top3", [(d.id, round(d.score, 4)) for d in before])

    section("2. 改写步骤：PromptBuilder 渲染提示词 → MockChatGenerator 产出关键词")
    pb = PromptBuilder(template=REWRITE_TEMPLATE, required_variables=["query"])
    kv("PromptBuilder 输入端口", sorted(pb.__haystack_input__.keys()))
    rendered = pb.run(query=ORIGINAL, history="（无）")["prompt"]
    kv("渲染后的提示词", rendered.replace("\n", " | "))
    gen = MockChatGenerator(response_fn=fake_llm_rewrite)
    reply = gen.run(messages=[ChatMessage.from_user(rendered)])["replies"][0]
    rewritten = reply.text
    kv("改写结果", rewritten)
    kv("回复 meta", {k: reply.meta[k] for k in ("model", "finish_reason", "usage")})

    section("3. 改写后：用关键词检索")
    after = bm25.run(query=rewritten)["documents"]
    kv("改写后 BM25 top3", [(d.id, round(d.score, 4)) for d in after])
    kv("改写前后 top1", (before[0].id if before else None, after[0].id if after else None))
    kv("原查询命中条数 vs 改写后命中条数", (len(before), len(after)))

    section("4. 多轮改写：ChatPromptBuilder 组装 system + user 消息")
    cpb = ChatPromptBuilder(
        template=[ChatMessage.from_system("你是检索改写器，只输出关键词。"), ChatMessage.from_user("{{ query }}")],
        required_variables=["query"],
    )
    msgs = cpb.run(query=ORIGINAL)["prompt"]
    kv("消息角色序列", [m.role.value for m in msgs])
    kv("消息文本", [m.text for m in msgs])
    kv("生成器收到的消息条数", len(msgs))
    kv("改写器读取全部消息后的输出", gen.run(messages=msgs)["replies"][0].text)

    section("5. 错误路径：必填变量缺失")
    try:
        pb.run()
        kv("缺少 query", "没有报错（不符合预期）")
    except Exception as e:
        kv("缺少 query", f"{type(e).__name__}: {e}")
    try:
        ChatPromptBuilder(template="not-a-list")
        kv("template 非列表", "没有报错（不符合预期）")
    except Exception as e:
        kv("template 非列表", f"{type(e).__name__}: {e}")

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.dataclasses import ChatMessage as RChatMessage
        from haystack.components.builders import ChatPromptBuilder as RChatPromptBuilder, PromptBuilder as RPromptBuilder
        from haystack.components.generators.chat import MockChatGenerator as RMockChatGenerator

        from _support import build_real_store

        rpb = RPromptBuilder(template=REWRITE_TEMPLATE, required_variables=["query"])
        r_rendered = rpb.run(query=ORIGINAL, history="（无）")["prompt"]
        kv("断言：PromptBuilder 渲染一致", r_rendered == rendered)
        rreply = RMockChatGenerator(response_fn=fake_llm_rewrite).run(messages=[RChatMessage.from_user(r_rendered)])["replies"][0]
        kv("断言：MockChatGenerator 改写结果一致", rreply.text == rewritten)
        kv("真实侧回复 meta 键", sorted(rreply.meta.keys()))
        rcpb = RChatPromptBuilder(
            template=[RChatMessage.from_system("你是检索改写器，只输出关键词。"), RChatMessage.from_user("{{ query }}")],
            required_variables=["query"],
        )
        rmsgs = rcpb.run(query=ORIGINAL)["prompt"]
        kv("断言：ChatPromptBuilder 消息一致", [m.role.value for m in rmsgs] == [m.role.value for m in msgs] and [m.text for m in rmsgs] == [m.text for m in msgs])
        rstore, _ = build_real_store(dim=16)
        r_after = rstore.bm25_retrieval(rewritten, top_k=3, scale_score=True)
        kv("断言：改写后 BM25 top3 一致", [(d.id, round(d.score, 4)) for d in r_after] == [(d.id, round(d.score, 4)) for d in after])
        r_before = rstore.bm25_retrieval(ORIGINAL, top_k=3, scale_score=True)
        kv("断言：改写前 BM25 top3 一致", [(d.id, round(d.score, 4)) for d in r_before] == [(d.id, round(d.score, 4)) for d in before])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：改写后 top1 = 线束文档，且命中条数 2 → 3", after[0].id == "doc::d_harness" and len(before) == 2 and len(after) == 3)
    kv("断言：改写后的 top1 分数明显更高", after[0].score > before[0].score)
    kv("断言：prompt 里保留了用户原问题", ORIGINAL in rendered)


if __name__ == "__main__":
    main()