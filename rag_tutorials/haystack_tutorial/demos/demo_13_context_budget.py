#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_13_context_budget.py —— 第 13 章 上下文预算：按预算选文、截断、重排后再拼 Prompt

对应章节：第 13 章（Context Budget）
真实源码：haystack/components/rankers/lost_in_the_middle.py（word_count_threshold 的预算语义）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_13_context_budget.py

说明：Haystack 3.6.0 没有 token 计数器组件（tiktoken 是可选依赖）。预算控制是 Harness 层职责：
本 demo 用「字符预算 + 词数预算」两种口径，演示 选文 → 重排 → 拼 Prompt → 越界检测 的完整账本。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import InMemoryBM25Retriever, LostInTheMiddleRanker, PromptBuilder  # noqa: E402

QUERY = "铜价 线束 报价 预测"
CHAR_BUDGET = 120
TEMPLATE = "回答用户问题。\n{{ context }}\n问题：{{ query }}"


def main() -> None:
    store, _ = build_mini_store(dim=16)
    hits = InMemoryBM25Retriever(document_store=store, top_k=10, scale_score=True).run(query=QUERY)["documents"]

    section("1. 候选项与长度账本（按相关分排序）")
    rows = [(d.id, round(d.score, 4), len(d.content)) for d in hits]
    kv("id / 分数 / 字符数", rows)
    kv("全部候选总字符", sum(r[2] for r in rows))
    kv("预算", f"{CHAR_BUDGET} 字符（约 {CHAR_BUDGET // 2} 汉字）")

    section("2. 策略 A：按相关分贪心选到预算耗尽")
    kept: list = []
    used = 0
    dropped: list[str] = []
    for d in hits:
        if used + len(d.content) <= CHAR_BUDGET:
            kept.append(d)
            used += len(d.content)
        else:
            dropped.append(d.id)
    kv("入选", [(d.id, len(d.content)) for d in kept])
    kv("已用字符 / 预算 / 利用率", (used, CHAR_BUDGET, f"{used / CHAR_BUDGET:.0%}"))
    kv("放不下而丢弃的", dropped)

    section("3. 策略 B：截断高相关文档而不是整篇丢弃")
    kept_b = []
    used_b = 0
    for d in hits:
        remain = CHAR_BUDGET - used_b
        if remain <= 0:
            break
        if len(d.content) <= remain:
            kept_b.append(d)
            used_b += len(d.content)
        else:
            from mini_haystack import Document as _D

            kept_b.append(_D(content=d.content[:remain], id=d.id, meta=dict(d.meta), score=d.score))
            used_b += remain
    kv("入选（最后一条被截断）", [(d.id, len(d.content)) for d in kept_b])
    kv("已用字符 / 预算", (used_b, CHAR_BUDGET))
    kv("断言：策略 B 利用率 = 100% 且至少保留 1 篇完整或半篇", used_b == CHAR_BUDGET and len(kept_b) >= 1)

    section("4. 选完再重排：LostInTheMiddleRanker 把最相关的放首尾")
    reordered = LostInTheMiddleRanker().run(documents=kept)["documents"]
    kv("重排后的 id 序", [d.id for d in reordered])
    kv("断言：重排不改变条数也不改变字符总量", sum(len(d.content) for d in reordered) == used)

    section("5. 拼 Prompt 并做越界检测")
    pb = PromptBuilder(template=TEMPLATE)
    context = "\n".join(f"[{i}] {d.content}" for i, d in enumerate(reordered, 1))
    prompt = pb.run(context=context, query=QUERY)["prompt"]
    kv("Prompt 字符数（含模板开销）", len(prompt))
    kv("正文 context 字符数", len(context))
    overhead = len(prompt) - len(context)
    kv("模板固定开销", overhead)
    hard_limit = CHAR_BUDGET + 40
    kv("是否超过硬上限（预算+模板余量）", len(prompt) > hard_limit)
    kv("若超限的降级动作", "去掉 1 篇尾部文档直到 len(prompt) <= hard_limit")

    section("6. 词数口径对照：LostInTheMiddleRanker(word_count_threshold=…)")
    words_total = sum(len(d.content.split()) for d in hits)
    kv("候选总词数（按空白切分，中文短句词数偏少）", words_total)
    for budget_words in (4, 9):
        r = LostInTheMiddleRanker(word_count_threshold=budget_words).run(documents=hits)["documents"]
        kv(f"word_count_threshold={budget_words} → 入选", [d.id for d in r])
    kv("教训：中文场景 len(content.split()) 严重低估长度，必须按字符或真实 tokenizer 计", True)

    section("7. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.components.rankers import LostInTheMiddleRanker as RRanker
        from haystack.components.builders import PromptBuilder as RPromptBuilder

        rstore_hits = [docs for docs in __import__("_support").build_real_store(dim=16)[0].bm25_retrieval(QUERY, top_k=10, scale_score=True)]
        kv("断言：候选相关序一致", [(d.id, round(d.score, 4)) for d in rstore_hits] == [(d.id, round(d.score, 4)) for d in hits])
        rkept = [d for d in rstore_hits if len(d.content) <= CHAR_BUDGET][:1]
        rr = RRanker(word_count_threshold=4).run(documents=rstore_hits)["documents"]
        mr = LostInTheMiddleRanker(word_count_threshold=4).run(documents=hits)["documents"]
        kv("断言：词数预算选文一致", [d.id for d in rr] == [d.id for d in mr])
        rpb = RPromptBuilder(template=TEMPLATE)
        kv("断言：Prompt 渲染一致", rpb.run(context=context, query=QUERY)["prompt"] == prompt)
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("8. 小结")
    kv("断言：策略 A 不超预算", used <= CHAR_BUDGET)
    kv("断言：策略 A 入选文档均完整", all(len(d.content) == len(store.storage[d.id].content) for d in kept))
    kv("断言：预算不足时必然丢文档或被截断", len(kept) < len(hits) or sum(len(d.content) for d in hits) <= CHAR_BUDGET)


if __name__ == "__main__":
    main()