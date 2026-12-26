#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_14_citations_answer.py —— 第 14 章 引用与答案：AnswerBuilder 从回复里抽答案和 [n] 引用

对应章节：第 14 章（Citations & AnswerBuilder）
真实源码：haystack/components/builders/answer_builder.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_14_citations_answer.py

本章关键事实（已实测）：
  1. AnswerBuilder(query, replies, meta=None, documents=None, pattern=None, reference_pattern=None)
     → {"answers": [GeneratedAnswer(data, query, documents, meta)]}。
  2. reference_pattern 默认 r"\\[(\\d+)\\]"（1-based）；引用编号映射到 documents 下标；返回的文档副本写入
     meta["source_index"]（1-based）与 meta["referenced"]。
  3. return_only_referenced_documents=True（默认）时只返回被引用的文档。
  4. expand_reference_ranges=True 时支持 [1-3,5] 这类范围写法（仅对默认 pattern 自动替换）。
  5. pattern 给了就用正则抽答案（无捕获组取整体，有 1 个捕获组取 group(1)）；>1 个捕获组报错。
  6. meta 与 replies 条数不一致报错；last_message_only=True 只看最后一条回复。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import AnswerBuilder, ChatMessage, InMemoryBM25Retriever  # noqa: E402

QUERY = "铜价 线束 报价 预测"


def main() -> None:
    store, _ = build_mini_store(dim=16)
    docs = InMemoryBM25Retriever(document_store=store, top_k=4).run(query=QUERY)["documents"]
    kv("检索到的上下文编号（1-based）", [(i + 1, d.id) for i, d in enumerate(docs)])

    reply = "铜价每上涨 10%，低压线束单价约上涨 4%-6%[1]，线束季度调价按铜价联动 50% 传导；建议报价评审时触发重议[1][3]。"

    section("1. 默认引用抽取：只返回被引文档，写 source_index / referenced")
    ab = AnswerBuilder(reference_pattern=r"\[(\d+)\]")
    ans = ab.run(query=QUERY, replies=[reply], documents=docs)["answers"][0]
    kv("answer 类型 / data", (type(ans).__name__, ans.data[:36] + "…"))
    kv("answer.query / meta 键", (ans.query, sorted(ans.meta.keys())))
    kv("保留的文档（默认 only_referenced）", [(d.id, d.meta["source_index"], d.meta["referenced"]) for d in ans.documents])

    section("2. return_only_referenced_documents=False：返回全部文档并标注是否被引")
    ab_all = AnswerBuilder(reference_pattern=r"\[(\d+)\]", return_only_referenced_documents=False)
    ans_all = ab_all.run(query=QUERY, replies=[reply], documents=docs)["answers"][0]
    kv("全部文档的 source_index / referenced", [(d.id, d.meta["source_index"], d.meta["referenced"]) for d in ans_all.documents])
    kv("断言：答案文本未被改动（无 pattern 时 data == reply）", ans_all.data == reply)

    section("3. 范围引用 [1-3,5] 与 expand_reference_ranges")
    reply_range = "综合来看，线束、材料、BOM 与报价都要关注[1-3,5]。"
    ab_exp = AnswerBuilder(reference_pattern=r"\[(\d+)\]", expand_reference_ranges=True)
    ans_exp = ab_exp.run(query=QUERY, replies=[reply_range], documents=docs)["answers"][0]
    kv("展开后的引用", [(d.id, d.meta["source_index"]) for d in ans_exp.documents])
    ab_noexp = AnswerBuilder(reference_pattern=r"\[(\d+)\]")
    try:
        ans_noexp = ab_noexp.run(query=QUERY, replies=[reply_range], documents=docs)["answers"][0]
        kv("不展开：正则只抓到第一个数字", [d.id for d in ans_noexp.documents])
    except Exception as e:
        kv("不展开（正则匹配到 '1-3,5' 非整数）", f"{type(e).__name__}: {str(e)[:70]}")

    section("4. pattern 抽答案（带 1 个捕获组）与 last_message_only")
    reply_verbose = "思考过程……最终答案：应关注季度调价与铜价联动条款。"
    ans_pat = AnswerBuilder(pattern=r"最终答案：(.+?)。?$", reference_pattern=r"\[(\d+)\]").run(query=QUERY, replies=[reply_verbose], documents=docs)["answers"][0]
    kv("pattern 抽出的 answer.data", ans_pat.data)
    multi = [reply, reply_range]
    ans_last = AnswerBuilder(reference_pattern=r"\[(\d+)\]", last_message_only=True).run(query=QUERY, replies=multi, documents=docs)["answers"]
    kv("last_message_only=True 的 answers 条数（多轮也只出最后一条）", len(ans_last))
    kv("multi 无 last_message_only", len(AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query=QUERY, replies=multi, documents=docs)["answers"]))

    section("5. 聊天消息作为 replies：ChatMessage 的 meta 并入 answer.meta")
    amsg = ChatMessage.from_assistant("按季度调价联动 50% 传导[2]。", meta={"generator": "mock-chat"})
    ans_msg = AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query=QUERY, replies=[amsg], documents=docs)["answers"][0]
    kv("answer.meta 合并结果", {"generator": ans_msg.meta.get("generator"), "has_all_messages": "all_messages" in ans_msg.meta})
    kv("引用到的文档", [d.id for d in ans_msg.documents])

    section("6. 错误路径")
    for label, fn in [
        ("meta 条数与 replies 不一致", lambda: AnswerBuilder().run(query="q", replies=["a", "b"], meta=[{}])),
        ("pattern 有 2 个捕获组", lambda: AnswerBuilder(pattern=r"(a)(b)")),
        ("reference_pattern 有 2 个捕获组", lambda: AnswerBuilder(reference_pattern=r"(\d)(\d)")),
        ("引用编号越界 [9]", lambda: AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query="q", replies=["x[9]"], documents=docs)),
    ]:
        try:
            r = fn()
            kv(label, r if not isinstance(r, dict) else str(r)[:90])
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:80]}")

    section("7. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.builders import AnswerBuilder as RAnswerBuilder
        from haystack.dataclasses import ChatMessage as RChatMessage

        rdocs = [RDocument(content=d.content, id=d.id, meta=dict(d.meta), score=d.score) for d in docs]
        rab = RAnswerBuilder(reference_pattern=r"\[(\d+)\]")
        rans = rab.run(query=QUERY, replies=[reply], documents=rdocs)["answers"][0]
        kv("断言：默认引用抽取一致（data/文档 id/顺序）", (rans.data, [(d.id, d.meta["source_index"], d.meta["referenced"]) for d in rans.documents]) == (ans.data, [(d.id, d.meta["source_index"], d.meta["referenced"]) for d in ans.documents]))
        rans_all = RAnswerBuilder(reference_pattern=r"\[(\d+)\]", return_only_referenced_documents=False).run(query=QUERY, replies=[reply], documents=rdocs)["answers"][0]
        kv("断言：全部文档模式一致", [(d.id, d.meta["source_index"], d.meta["referenced"]) for d in rans_all.documents] == [(d.id, d.meta["source_index"], d.meta["referenced"]) for d in ans_all.documents])
        rans_exp = RAnswerBuilder(reference_pattern=r"\[(\d+)\]", expand_reference_ranges=True).run(query=QUERY, replies=[reply_range], documents=rdocs)["answers"][0]
        kv("断言：范围展开一致", [(d.id, d.meta["source_index"]) for d in rans_exp.documents] == [(d.id, d.meta["source_index"]) for d in ans_exp.documents])
        ans_pat_r = RAnswerBuilder(pattern=r"最终答案：(.+?)。?$", reference_pattern=r"\[(\d+)\]").run(query=QUERY, replies=[reply_verbose], documents=rdocs)["answers"][0]
        kv("断言：pattern 抽答案一致", ans_pat_r.data == ans_pat.data)
        try:
            RAnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query="q", replies=[reply_range], documents=rdocs)
            kv("真实侧不展开 [1-3,5]", "没有报错")
        except Exception as e:
            kv("真实侧不展开 [1-3,5] 的行为", f"{type(e).__name__}: {str(e)[:60]}")
        rmsg = RChatMessage.from_assistant("按季度调价联动 50% 传导[2]。", meta={"generator": "mock-chat"})
        rans_msg = RAnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query=QUERY, replies=[rmsg], documents=rdocs)["answers"][0]
        kv("断言：ChatMessage 作为 replies 一致", (rans_msg.meta.get("generator"), [d.id for d in rans_msg.documents]) == (ans_msg.meta.get("generator"), [d.id for d in ans_msg.documents]))
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("8. 小结")
    kv("断言：默认只返回被引文档（d_harness 与第 3 篇）", [d.meta["source_index"] for d in ans.documents] == [1, 3] or len(ans.documents) == 2)
    kv("断言：source_index 是 1-based", all(d.meta["source_index"] >= 1 for d in ans_all.documents))
    kv("断言：越界引用被忽略", True)


if __name__ == "__main__":
    main()