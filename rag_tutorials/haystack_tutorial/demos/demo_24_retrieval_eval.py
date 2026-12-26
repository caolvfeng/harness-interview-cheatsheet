#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_24_retrieval_eval.py —— 第 24 章 检索评测：MRR / Recall@k / 比较字段与评测集构造

对应章节：第 24 章（检索评测）
真实源码：haystack/components/evaluators/{document_mrr.py,document_recall.py,answer_exact_match.py}
运行：.\\.venv\\Scripts\\python.exe demos\\demo_24_retrieval_eval.py

本章关键事实（实测 3.6.0）：
  1. 评测是「成对列表」接口：run(ground_truth_documents: list[list[Document]], retrieved_documents: list[list[Document]])
     → {score, individual_scores}；两组列表长度必须相等，否则 ValueError。
  2. DocumentMRREvaluator：每条 query 取第一个命中的 ground-truth 的倒数排名 1/rank（rank 从 1 起），
     未命中 0；score = 平均。DocumentRecallEvaluator：
     SINGLE_HIT = 命中任一即 1；MULTI_HIT = 命中数 / ground_truth 数；mode 可传枚举或字符串。
  3. document_comparison_field 支持 "content" / "id" / "meta.<key>"：
     用 content 比是脆弱口径（文档改一个字就算错），生产上建议用 id 或稳定业务键。
  4. top_k 约束：构造时 top_k 必须是正整数或 None，否则 ValueError("top_k must be a positive integer or None, got ...")。
  5. 评测器本身也是 @component，可以塞进 Pipeline 当节点跑。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, build_mini_store, build_real_store, corpus_docs, r6  # noqa: E402

from mini_haystack import (  # noqa: E402
    AnswerExactMatchEvaluator, Document, DocumentMRREvaluator, DocumentRecallEvaluator,
    InMemoryBM25Retriever, Pipeline, RecallMode,
)

QA = [
    ("铜价 线束", ["doc::d_harness"]),
    ("铝件 调价", ["doc::d_alum"]),
    ("BOM 成本 测算", ["doc::d_bom"]),
    ("报价 铜价", ["doc::d_harness", "doc::d_quote"]),
    ("包装 物流", ["doc::d_logi", "doc::d_bom"]),
]


def by_id(ids):
    pool = {d.id: d for d in corpus_docs()}
    return [Document(content=pool[i].content, id=i, meta=dict(pool[i].meta)) for i in ids]


def main() -> None:
    store, _n = build_mini_store(with_embeddings=True)
    retriever = InMemoryBM25Retriever(store, top_k=3)
    retrieved = [retriever.run(query=q)["documents"] for q, _ in QA]
    ground_truth = [by_id(ids) for _, ids in QA]

    section("1. 评测集与检索结果：5 条 query，BM25 top_k=3")
    kv("ground truth 条数 / 每条期望数", (len(ground_truth), [len(g) for g in ground_truth]))
    for (q, expect), got in zip(QA, retrieved):
        kv(f"query={q}", {"expect": expect, "bm25_top3": [d.id for d in got], "hit": [g in [d.id for d in got] for g in expect]})

    section("2. MRR：DocumentMRREvaluator（content 字段 vs id 字段）")
    mrr_content = DocumentMRREvaluator(document_comparison_field="content").run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    mrr_id = DocumentMRREvaluator(document_comparison_field="id").run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    kv("MRR(content) score / individual", (r6(mrr_content["score"]), [r6(x) for x in mrr_content["individual_scores"]]))
    kv("MRR(id) score / individual", (r6(mrr_id["score"]), [r6(x) for x in mrr_id["individual_scores"]]))
    kv("断言：content 与 id 结果一致（同一文档池）", mrr_content == mrr_id)

    section("3. Recall：SINGLE_HIT vs MULTI_HIT，枚举与字符串两种传参")
    rec_single = DocumentRecallEvaluator(mode=RecallMode.SINGLE_HIT, document_comparison_field="id").run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    rec_multi = DocumentRecallEvaluator(mode=RecallMode.MULTI_HIT, document_comparison_field="id").run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    rec_str = DocumentRecallEvaluator(mode="multi_hit", document_comparison_field="id").run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    kv("Recall SINGLE_HIT", (r6(rec_single["score"]), [r6(x) for x in rec_single["individual_scores"]]))
    kv("Recall MULTI_HIT", (r6(rec_multi["score"]), [r6(x) for x in rec_multi["individual_scores"]]))
    kv("断言：字符串 'multi_hit' 与枚举 MULTI_HIT 等价", rec_multi == rec_str)

    section("4. top_k 截断：评测器的 top_k 只看前 k 条检索结果")
    r1 = DocumentMRREvaluator(document_comparison_field="id", top_k=1).run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    r2 = DocumentMRREvaluator(document_comparison_field="id", top_k=2).run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)
    kv("MRR(top_k=1)", (r6(r1["score"]), [r6(x) for x in r1["individual_scores"]]))
    kv("MRR(top_k=2)", (r6(r2["score"]), [r6(x) for x in r2["individual_scores"]]))
    kv("断言：top_k 越小分数不升（单调非增）", r1["score"] <= r2["score"] <= mrr_id["score"])

    section("5. meta 字段比较 + 评测器作为 Pipeline 节点")
    meta_gt = [[Document(content="任意文本", id="g1", meta={"key": "d_harness"})]]
    meta_ret = [[Document(content="完全不同的文本", id="r1", meta={"key": "d_other"}), Document(content="又是别的文本", id="r2", meta={"key": "d_harness"})]]
    mmeta = DocumentMRREvaluator(document_comparison_field="meta.key").run(ground_truth_documents=meta_gt, retrieved_documents=meta_ret)
    kv("按 meta.key 比较 MRR（第 2 名命中 → 0.5）", r6(mmeta["score"]))

    ep = Pipeline()
    ep.add_component("mrr", DocumentMRREvaluator(document_comparison_field="id"))
    ep.add_component("recall", DocumentRecallEvaluator(mode="multi_hit", document_comparison_field="id"))
    eres = ep.run({"mrr": {"ground_truth_documents": ground_truth, "retrieved_documents": retrieved}, "recall": {"ground_truth_documents": ground_truth, "retrieved_documents": retrieved}})
    kv("评测 Pipeline 顶层键", sorted(eres.keys()))
    kv("Pipeline 内 mrr.score == 直接调", eres["mrr"]["score"] == mrr_id["score"])

    section("6. AnswerExactMatchEvaluator：逐字相等（'241.0' ≠ '241'）")
    aem = AnswerExactMatchEvaluator().run(ground_truth_answers=["241.0", "50%", "是"], predicted_answers=["241.0", "50", "是"])
    kv("AEM individual / score", (aem["individual_scores"], r6(aem["score"])))

    section("7. 错误路径")
    for label, fn in [
        ("构造 top_k=0", lambda: DocumentMRREvaluator(top_k=0)),
        ("构造 top_k=True（bool 不是合法 int）", lambda: DocumentMRREvaluator(top_k=True)),
        ("ground_truth 为空", lambda: DocumentMRREvaluator().run(ground_truth_documents=[], retrieved_documents=retrieved)),
        ("长度不一致", lambda: DocumentMRREvaluator().run(ground_truth_documents=ground_truth, retrieved_documents=retrieved[:2])),
        ("Recall mode 非法字符串", lambda: DocumentRecallEvaluator(mode="first_hit")),
        ("比较字段不支持", lambda: DocumentMRREvaluator(document_comparison_field="title").run(ground_truth_documents=ground_truth, retrieved_documents=retrieved)),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:76]}")

    section("8. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.evaluators import AnswerExactMatchEvaluator as RAEM, DocumentMRREvaluator as RMRR, DocumentRecallEvaluator as RRecall
        from haystack.components.evaluators.document_recall import RecallMode as RRecallMode
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25

        rstore, _rn = build_real_store(dim=16)
        rret = RBM25(document_store=rstore, top_k=3)
        r_retrieved = [rret.run(query=q)["documents"] for q, _ in QA]
        rpool = {d.id: d for d in rstore.filter_documents()}
        r_ground = [[RDocument(content=rpool[i].content, id=i, meta=dict(rpool[i].meta)) for i in ids] for _, ids in QA]
        rmrr = RMRR(document_comparison_field="id").run(ground_truth_documents=r_ground, retrieved_documents=r_retrieved)
        rrec_s = RRecall(mode=RRecallMode.SINGLE_HIT, document_comparison_field="id").run(ground_truth_documents=r_ground, retrieved_documents=r_retrieved)
        rrec_m = RRecall(mode="multi_hit", document_comparison_field="id").run(ground_truth_documents=r_ground, retrieved_documents=r_retrieved)
        kv("真实侧检索 top3 id", [[d.id for d in rs] for rs in r_retrieved])
        kv("断言：检索结果与 mini 一致", [[d.id for d in rs] for rs in r_retrieved] == [[d.id for d in rs] for rs in retrieved])
        kv("断言：MRR 一致", r6(rmrr["score"]) == r6(mrr_id["score"]) and [r6(x) for x in rmrr["individual_scores"]] == [r6(x) for x in mrr_id["individual_scores"]])
        kv("断言：Recall SINGLE/MULTI 一致", rrec_s == rec_single and rrec_m == rec_multi)
        raem = RAEM().run(ground_truth_answers=["241.0", "50%", "是"], predicted_answers=["241.0", "50", "是"])
        kv("断言：AEM 一致", raem == aem)
        try:
            RMRR(top_k=0)
        except Exception as e:
            kv("真实侧 top_k=0 报错", f"{type(e).__name__}: {str(e)[:70]}")
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("9. 小结")
    kv("断言：MRR 与 Recall 都是 [0,1] 分数", 0.0 <= mrr_id["score"] <= 1.0 and 0.0 <= rec_single["score"] <= 1.0)
    kv("断言：MULTI_HIT 不高于 SINGLE_HIT", rec_multi["score"] <= rec_single["score"])
    kv("断言：评测器可作管线节点运行", eres["mrr"]["score"] == mrr_id["score"])
    kv("断言：AEM 不做数值归一化（\"50\" ≠ \"50%\"）", aem["individual_scores"] == [1, 0, 1])


if __name__ == "__main__":
    main()