#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_28_capstone_contract_qa.py —— 第 28 章 综合案例：采购合同条款问答（入库→混合检索→带引用回答→评测）

对应章节：第 28 章（综合案例）
真实源码：haystack/components/{preprocessors/document_cleaner.py,preprocessors/document_splitter.py,
          embedders/mock_document_embedder.py,writers/document_writer.py,joiners/document_joiner.py,
          builders/chat_prompt_builder.py,builders/answer_builder.py}
运行：.\\.venv\\Scripts\\python.exe demos\\demo_28_capstone_contract_qa.py

本章关键事实：
  1. 入库管线：DocumentCleaner → DocumentSplitter(split_by="function" 按句号切) → MockDocumentEmbedder → DocumentWriter；
     切分后的子文档 id 是 <parent_id>-<index>，meta 里保留 parent。
  2. 问答管线：BM25 + Dense 两路 → DocumentJoiner(RRF) → ChatPromptBuilder(要求带 [n] 引用) → MockChatGenerator
     → AnswerBuilder（按 [n] 抽出被引用的文档，映射到 retrieved 下标）。
  3. AnswerBuilder 的引用是「1-based 下标」→ 下游展示时必须同时带出 documents，否则引用无法溯源。
  4. 闭环评测：检索端 Recall(MULTI_HIT, 按 id)，生成端 AnswerExactMatch / 引用命中。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, r6  # noqa: E402

from mini_haystack import (  # noqa: E402
    AnswerBuilder, AnswerExactMatchEvaluator, ChatMessage, ChatPromptBuilder, Document, DocumentCleaner,
    DocumentJoiner, DocumentRecallEvaluator, DocumentSplitter, DocumentWriter, InMemoryBM25Retriever,
    InMemoryDocumentStore, InMemoryEmbeddingRetriever, JoinMode, MockChatGenerator, MockDocumentEmbedder,
    MockTextEmbedder, Pipeline,
)

CONTRACT_DOCS = [
    ("c_price", "价格联动条款：线束铜价波动超过5%时，启动季度调价。调价基数以季度首月铜均价为准。", {"cat": "价格", "dept": "采购"}),
    ("c_pay", "账期条款：验收合格后60天付款。逾期付款按日万分之五计息。", {"cat": "账期", "dept": "采购"}),
    ("c_warranty", "质保条款：整车质保3年或10万公里。", {"cat": "质保", "dept": "采购"}),
    ("c_logi", "包装物流条款：外箱循环使用，运费按月度对账。", {"cat": "物流", "dept": "采购"}),
]


def contract_docs() -> list[Document]:
    return [
        Document(content=text, id=f"contract::{key}", meta={"key": key, "year": 2026, **meta})
        for key, text, meta in CONTRACT_DOCS
    ]


def split_sentences(content: str) -> list[str]:
    return [s + "。" for s in (content or "").split("。") if s.strip()]


QA = [
    ("铜价 调价 条款", "线束铜价波动超过5%时启动季度调价[1]。", "价格联动条款：线束铜价波动超过5%时，启动季度调价。"),
    ("账期 付款", "验收合格后60天付款[1]。", "账期条款：验收合格后60天付款。"),
    ("质保 期限", "整车质保3年或10万公里[1]。", "质保条款：整车质保3年或10万公里。"),
]

PROMPT_TMPL = "你是采购合同助手。只依据下列条款回答，并在句末用 [n] 标注来源。\n{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}问：{{ query }}"


def capstone_answer(messages, tools=None) -> ChatMessage:
    qline = "\n".join(m.text or "" for m in messages).splitlines()[-1]
    if "铜价" in qline:
        return ChatMessage.from_assistant("线束铜价波动超过5%时启动季度调价[1]。")
    if "账期" in qline:
        return ChatMessage.from_assistant("验收合格后60天付款[1]。")
    if "质保" in qline:
        return ChatMessage.from_assistant("整车质保3年或10万公里[1]。")
    return ChatMessage.from_assistant("未找到相关条款[1]。")


def build_ingest(dim: int = 16):
    p = Pipeline()
    p.add_component("cleaner", DocumentCleaner())
    p.add_component("splitter", DocumentSplitter(split_by="function", splitting_function=split_sentences, split_length=1))
    p.add_component("embedder", MockDocumentEmbedder(dimension=dim))
    p.add_component("writer", DocumentWriter(document_store=InMemoryDocumentStore()))
    p.connect("cleaner.documents", "splitter.documents")
    p.connect("splitter.documents", "embedder.documents")
    p.connect("embedder.documents", "writer.documents")
    return p


def build_qa(store) -> Pipeline:
    p = Pipeline()
    p.add_component("bm25", InMemoryBM25Retriever(store, top_k=4))
    p.add_component("text_embedder", MockTextEmbedder(dimension=16))
    p.add_component("dense", InMemoryEmbeddingRetriever(store, top_k=4))
    p.add_component("joiner", DocumentJoiner(join_mode=JoinMode.RECIPROCAL_RANK_FUSION, top_k=3))
    p.add_component("prompt", ChatPromptBuilder(template=[ChatMessage.from_user(PROMPT_TMPL)], required_variables=["query", "documents"]))
    p.add_component("gen", MockChatGenerator(response_fn=capstone_answer))
    p.add_component("answers", AnswerBuilder(reference_pattern=r"\[(\d+)\]"))
    p.connect("text_embedder.embedding", "dense.query_embedding")
    p.connect("bm25.documents", "joiner.documents")
    p.connect("dense.documents", "joiner.documents")
    p.connect("joiner.documents", "prompt.documents")
    p.connect("prompt.prompt", "gen.messages")
    p.connect("joiner.documents", "answers.documents")
    p.connect("gen.replies", "answers.replies")
    return p


def ask(p: Pipeline, question: str):
    res = p.run(
        {
            "bm25": {"query": question},
            "text_embedder": {"text": question},
            "prompt": {"query": question},
            "answers": {"query": question},
        },
        include_outputs_from={"joiner", "answers"},
    )
    ans = res["answers"]["answers"][0]
    return res, ans


def main() -> None:
    section("1. 入库管线：cleaner → splitter(按句号) → embedder → writer")
    ing = build_ingest(16)
    docs = contract_docs()
    out = ing.run({"cleaner": {"documents": docs}})
    store = ing.get_component("writer").document_store
    kv("入库文档数", out["writer"]["documents_written"])
    kv("store 内文档 id（前 6）", [d.id for d in store.filter_documents()][:6])
    kv("子文档 meta 键", sorted(store.filter_documents()[0].meta.keys()))
    kv("断言：子文档 meta 带 source_id 指向父文档", all(d.meta.get("source_id") for d in store.filter_documents()))
    kv("store 内文档带向量？", all(d.embedding is not None for d in store.filter_documents()))

    section("2. 问答管线：BM25 + Dense → RRF → 带引用回答 → AnswerBuilder")
    qa = build_qa(store)
    kv("问答管线组件数", len(list(qa.walk())))
    answers = []
    retrieved = []
    for q, _, gt_id in QA:
        res, ans = ask(qa, q)
        answers.append(ans.data)
        retrieved.append(res["joiner"]["documents"])
        kv(f"Q={q}", {
            "rrf_top3": [d.content[:14] for d in res["joiner"]["documents"]],
            "answer": ans.data,
            "ref_docs": [d.content[:14] for d in ans.documents],
            "meta_keys": sorted(ans.meta.keys()),
        })

    section("3. 引用溯源：AnswerBuilder 输出的 documents 就是 [1] 指向的文档")
    res0, ans0 = ask(qa, QA[0][0])
    top1 = res0["joiner"]["documents"][0]
    kv("[1] 对应 retrieved 第 1 条?", top1.id == ans0.documents[0].id)
    kv("answer.meta 内容", {k: (v if not isinstance(v, list) else len(v)) for k, v in ans0.meta.items()})

    section("4. 闭环评测：检索 Recall(MULTI_HIT) + 生成 AEM")
    rec = DocumentRecallEvaluator(mode="multi_hit", document_comparison_field="content").run(
        ground_truth_documents=[[Document(content=gt_clause)] for _, _, gt_clause in QA],
        retrieved_documents=retrieved,
    )
    aem = AnswerExactMatchEvaluator().run(ground_truth_answers=[gt for _, gt, _ in QA], predicted_answers=answers)
    kv("Recall(MULTI_HIT) individual / score", ([r6(x) for x in rec["individual_scores"]], r6(rec["score"])))
    kv("AEM individual / score", (aem["individual_scores"], r6(aem["score"])))
    kv("断言：三条条款都被召回进 top3", rec["score"] == 1.0)
    kv("三条 query 的 RRF top1 文本", [ds[0].content for ds in retrieved])
    ranks = [[d.content for d in ds].index(gt) + 1 if gt in [d.content for d in ds] else None for ds, (_, _, gt) in zip(retrieved, QA)]
    kv("目标条款在 RRF top3 中的名次（1-based）", ranks)
    kv("断言：RRF top3 覆盖目标条款原文", all(gt in [d.content for d in ds] for ds, (_, _, gt) in zip(retrieved, QA)))

    section("5. 真实侧对照（haystack 3.6.0）：同语料同切分同管线")
    if real_available():
        from haystack import Document as RDocument, Pipeline as RPipeline
        from haystack.components.builders import AnswerBuilder as RAnswerBuilder, ChatPromptBuilder as RChatPromptBuilder
        from haystack.components.embedders import MockDocumentEmbedder as RMockDocEmb, MockTextEmbedder as RMockTextEmb
        from haystack.components.generators.chat import MockChatGenerator as RMockGen
        from haystack.components.joiners import DocumentJoiner as RJoiner
        from haystack.components.joiners.document_joiner import JoinMode as RJoinMode
        from haystack.components.preprocessors import DocumentCleaner as RCleaner, DocumentSplitter as RSplitter
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25, InMemoryEmbeddingRetriever as RDense
        from haystack.components.writers import DocumentWriter as RWriter
        from haystack.dataclasses import ChatMessage as RChatMessage
        from haystack.document_stores.in_memory import InMemoryDocumentStore as RStore

        rdocs = [RDocument(content=t, id=f"contract::{k}", meta={"key": k, "year": 2026, **m}) for k, t, m in CONTRACT_DOCS]
        rstore = RStore()
        ring = RPipeline()
        ring.add_component("cleaner", RCleaner())
        ring.add_component("splitter", RSplitter(split_by="function", splitting_function=lambda content: [s + "。" for s in content.split("。") if s.strip()], split_length=1))
        ring.add_component("embedder", RMockDocEmb(dimension=16))
        ring.add_component("writer", RWriter(document_store=rstore))
        ring.connect("cleaner.documents", "splitter.documents")
        ring.connect("splitter.documents", "embedder.documents")
        ring.connect("embedder.documents", "writer.documents")
        rout = ring.run({"cleaner": {"documents": rdocs}})
        kv("真实侧入库文档数", rout["writer"]["documents_written"])
        kv("断言：入库数一致", rout["writer"]["documents_written"] == out["writer"]["documents_written"])
        kv("断言：子文档 id 一致", [d.id for d in rstore.filter_documents()] == [d.id for d in store.filter_documents()])

        def r_answer(messages, tools=None):
            qline = "\n".join(m.text or "" for m in messages).splitlines()[-1]
            if "铜价" in qline:
                return RChatMessage.from_assistant("线束铜价波动超过5%时启动季度调价[1]。")
            if "账期" in qline:
                return RChatMessage.from_assistant("验收合格后60天付款[1]。")
            if "质保" in qline:
                return RChatMessage.from_assistant("整车质保3年或10万公里[1]。")
            return RChatMessage.from_assistant("未找到相关条款[1]。")

        rqa = RPipeline()
        rqa.add_component("bm25", RBM25(document_store=rstore, top_k=4))
        rqa.add_component("text_embedder", RMockTextEmb(dimension=16))
        rqa.add_component("dense", RDense(document_store=rstore, top_k=4))
        rqa.add_component("joiner", RJoiner(join_mode=RJoinMode.RECIPROCAL_RANK_FUSION, top_k=3))
        rqa.add_component("prompt", RChatPromptBuilder(template=[RChatMessage.from_user(PROMPT_TMPL)], required_variables=["query", "documents"]))
        rqa.add_component("gen", RMockGen(response_fn=r_answer))
        rqa.add_component("answers", RAnswerBuilder(reference_pattern=r"\[(\d+)\]"))
        rqa.connect("text_embedder.embedding", "dense.query_embedding")
        rqa.connect("bm25.documents", "joiner.documents")
        rqa.connect("dense.documents", "joiner.documents")
        rqa.connect("joiner.documents", "prompt.documents")
        rqa.connect("prompt.prompt", "gen.messages")
        rqa.connect("joiner.documents", "answers.documents")
        rqa.connect("gen.replies", "answers.replies")
        ranswers = []
        rretrieved = []
        for q, _, _ in QA:
            rr = rqa.run(
                {"bm25": {"query": q}, "text_embedder": {"text": q}, "prompt": {"query": q}, "answers": {"query": q}},
                include_outputs_from={"joiner"},
            )
            rans = rr["answers"]["answers"][0]
            ranswers.append(rans.data)
            rretrieved.append(rr["joiner"]["documents"])
        kv("真实侧 rrf_top3", [[d.content[:14] for d in ds] for ds in rretrieved])
        kv("真实侧 answers", ranswers)
        kv("真实侧 ref_docs", [[d.content[:14] for d in a.documents] for a in [rqa.run({"bm25": {"query": QA[0][0]}, "text_embedder": {"text": QA[0][0]}, "prompt": {"query": QA[0][0]}, "answers": {"query": QA[0][0]}})["answers"]["answers"][0]]])
        kv("断言：回答文本与 mini 一致", ranswers == answers)
        kv("断言：RRF top3 id 与 mini 一致", [[d.id for d in ds] for ds in rretrieved] == [[d.id for d in ds] for ds in retrieved])
        raem = AnswerExactMatchEvaluator().run(ground_truth_answers=[gt for _, gt, _ in QA], predicted_answers=ranswers)
        kv("断言：AEM 一致", raem == aem)
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：入库子文档数 = 6（4 父文档按句号切：2+2+1+1）", out["writer"]["documents_written"] == 6)
    kv("断言：AEM = 1.0（引用格式统一）", r6(aem["score"]) == 1.0)
    kv("断言：引用文档 = RRF top1", ans0.documents[0].id == top1.id)


if __name__ == "__main__":
    main()