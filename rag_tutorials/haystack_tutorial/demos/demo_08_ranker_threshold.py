#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_08_ranker_threshold.py —— 第 8 章 重排与阈值：LostInTheMiddleRanker 重排 / 截断 / 词数预算 + 分数阈值

对应章节：第 8 章（Ranker 与阈值过滤）
真实源码：haystack/components/rankers/lost_in_the_middle.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_08_ranker_threshold.py

本章关键事实（已实测）：
  1. LostInTheMiddleRanker 不改变分数、只改顺序：按相关性序把第 1 名放首位，之后每来一名都插入中点，
     最终最相关的在首尾、较弱的在中间（缓解 LLM 的 lost-in-the-middle 效应）。
  2. 先按 id 去重（保留分数更高者）→ 再 top_k 截断 → 再重排。
  3. word_count_threshold 是「按原始相关性顺序累计 len(content.split())，达到阈值就停」，当前文档整篇计入。
  4. Haystack 的 Retriever/Ranker 没有 score_threshold 参数：阈值过滤要由上层 Harness 自己按 score 过滤。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    Document, InMemoryBM25Retriever, LostInTheMiddleRanker,
)

QUERY = "铜价 线束 报价"
SCORE_THRESHOLD = 0.55


def main() -> None:
    store, _ = build_mini_store(dim=16)
    hits = InMemoryBM25Retriever(document_store=store, top_k=10, scale_score=True).run(query=QUERY)["documents"]

    section("1. 输入：BM25（scale_score=True）相关序")
    kv("相关序 top5（id, score）", [(d.id, round(d.score, 4)) for d in hits])

    section("2. LostInTheMiddleRanker：只改顺序不改分数")
    ranker = LostInTheMiddleRanker()
    reordered = ranker.run(documents=hits)["documents"]
    kv("重排后 id 序", [d.id for d in reordered])
    kv("分数集合是否不变", sorted(round(d.score, 4) for d in reordered) == sorted(round(d.score, 4) for d in hits))
    kv("第 1 名仍在首位", reordered[0].id == hits[0].id)
    kv("插中点规则：按 1,2,... 逐一插入中点", "insertion_index = len(indices)//2 + len(indices)%2")

    section("3. top_k 先截断再重排")
    r3 = LostInTheMiddleRanker(top_k=3).run(documents=hits)["documents"]
    kv("top_k=3 → 只含前 3 名，顺序", [d.id for d in r3])
    kv("run(top_k=4) 覆盖构造参数", [d.id for d in ranker.run(documents=hits, top_k=4)["documents"]])
    kv("输入不足 top_k（3 条 → top_k=10）", [d.id for d in LostInTheMiddleRanker(top_k=10).run(documents=hits[:3])["documents"]])

    section("4. word_count_threshold：按原始相关序累计词数预算")
    kv("每条文档的词数（content.split）", [(d.id, len(d.content.split())) for d in hits])
    for budget in (5, 9, 14):
        r = LostInTheMiddleRanker(word_count_threshold=budget).run(documents=hits)["documents"]
        kv(f"word_count_threshold={budget} → 选中条数/顺序", (len(r), [d.id for d in r]))

    section("5. 去重：同 id 只留分数更高者")
    dup_hi = Document(content=hits[2].content, id=hits[2].id, meta=dict(hits[2].meta), score=9.9)
    deduped = LostInTheMiddleRanker().run(documents=[hits[0], hits[1], hits[2], dup_hi])["documents"]
    kv("含重复 id（9.9 高分版在后）→ 结果条数与顺序", (len(deduped), [d.id for d in deduped]))
    kv("重复 id 保留的是高分版", [round(d.score, 4) for d in deduped if d.id == hits[2].id])

    section("6. 分数阈值：Haystack 不提供，由 Harness 上层按 score 过滤")
    kv(f"阈值 score >= {SCORE_THRESHOLD}", [(d.id, round(d.score, 4)) for d in hits if (d.score or 0.0) >= SCORE_THRESHOLD])
    kv(f"阈值 score >= 0.60", [(d.id, round(d.score, 4)) for d in hits if (d.score or 0.0) >= 0.60])
    kv("阈值切断后的条数（从 hits 里）", sum(1 for d in hits if d.score >= SCORE_THRESHOLD))

    section("7. 非法参数错误路径")
    for label, fn in [
        ("构造 top_k=0", lambda: LostInTheMiddleRanker(top_k=0)),
        ("构造 word_count_threshold=0", lambda: LostInTheMiddleRanker(word_count_threshold=0)),
        ("run(top_k=-1)", lambda: ranker.run(documents=hits, top_k=-1)),
        ("文档 content=None", lambda: ranker.run(documents=[Document(content=None, id="x")])),
        ("空列表", lambda: ranker.run(documents=[])),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:76]}")

    section("8. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.rankers import LostInTheMiddleRanker as RRanker

        from _support import build_real_store

        rstore, _ = build_real_store(dim=16)
        rhits = rstore.bm25_retrieval(QUERY, top_k=10, scale_score=True)
        kv("断言：输入相关序一致", [d.id for d in rhits] == [d.id for d in hits])
        for kw in ({}, {"top_k": 3}, {"top_k": 4}, {"word_count_threshold": 5}, {"word_count_threshold": 9}, {"word_count_threshold": 14}):
            rr = RRanker(**kw).run(documents=rhits)["documents"]
            mr = LostInTheMiddleRanker(**kw).run(documents=hits)["documents"]
            kv(f"断言：{kw or '默认'} 顺序一致", [d.id for d in rr] == [d.id for d in mr])
            kv("  真实侧顺序", [d.id for d in rr])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("9. 小结")
    kv("断言：重排不丢文档、不改分数", sorted(d.id for d in reordered) == sorted(d.id for d in hits))
    kv("断言：top_k=3 的集合 = 原相关序前 3 名", {d.id for d in r3} == {d.id for d in hits[:3]})
    kv("断言：重排后第 1 名仍是原第 1 名", reordered[0].id == hits[0].id)
    kv("断言：阈值过滤是显式列表推导，不是组件参数", "score_threshold" not in LostInTheMiddleRanker.__init__.__code__.co_varnames)


if __name__ == "__main__":
    main()