#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prelude_01_first_rag.py —— 前置课：用 7 个组件拼出第一条 Haystack 管道

对应章节：第零篇 0.1
真实源码：haystack/core/pipeline/base.py、haystack/components/{builders,generators,retrievers,joiners}
运行：.\\.venv\\Scripts\\python.exe demos\\prelude_01_first_rag.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, build_real_store, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    AnswerBuilder, ChatMessage, ChatPromptBuilder, DocumentJoiner, InMemoryBM25Retriever,
    InMemoryEmbeddingRetriever, MockChatGenerator, MockTextEmbedder, Pipeline,
)

QUERY = "铜价上涨会怎样影响线束成本？"
ANSWER = "线束单价随铜价上行，通常按季度调价[1]。"


def build_mini():
    store, written = build_mini_store(dim=16)
    p = Pipeline()
    p.add_component("q_embed", MockTextEmbedder(dimension=16))
    p.add_component("emb_ret", InMemoryEmbeddingRetriever(document_store=store, top_k=3))
    p.add_component("bm25_ret", InMemoryBM25Retriever(document_store=store, top_k=3))
    p.add_component("joiner", DocumentJoiner(join_mode="reciprocal_rank_fusion", top_k=3))
    p.add_component("prompt", ChatPromptBuilder(template=[ChatMessage.from_user(
        "你是车型成本工程师。根据资料回答，引用要写 [编号]。\n{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}问题：{{ query }}")]))
    p.add_component("llm", MockChatGenerator(responses=[ANSWER]))
    p.add_component("answer", AnswerBuilder(reference_pattern=r"\[(\d+)\]"))
    p.connect("q_embed.embedding", "emb_ret.query_embedding")
    p.connect("emb_ret.documents", "joiner.documents")
    p.connect("bm25_ret.documents", "joiner.documents")
    p.connect("joiner.documents", "prompt.documents")
    p.connect("prompt.prompt", "llm.messages")
    p.connect("llm.replies", "answer.replies")
    p.connect("joiner.documents", "answer.documents")
    return p, store, written


def build_real():
    from haystack import Pipeline as RPipeline
    from haystack.components.builders import AnswerBuilder as RAnswerBuilder, ChatPromptBuilder as RChatPromptBuilder
    from haystack.components.generators.chat import MockChatGenerator as RMockChatGenerator
    from haystack.components.joiners import DocumentJoiner as RDocumentJoiner
    from haystack.components.retrievers.in_memory import (
        InMemoryBM25Retriever as RInMemoryBM25Retriever, InMemoryEmbeddingRetriever as RInMemoryEmbeddingRetriever,
    )
    from haystack.dataclasses import ChatMessage as RChatMessage
    from haystack.components.embedders import MockTextEmbedder as RMockTextEmbedder

    store, written = build_real_store(dim=16)
    p = RPipeline()
    p.add_component("q_embed", RMockTextEmbedder(dimension=16))
    p.add_component("emb_ret", RInMemoryEmbeddingRetriever(document_store=store, top_k=3))
    p.add_component("bm25_ret", RInMemoryBM25Retriever(document_store=store, top_k=3))
    p.add_component("joiner", RDocumentJoiner(join_mode="reciprocal_rank_fusion", top_k=3))
    p.add_component("prompt", RChatPromptBuilder(template=[RChatMessage.from_user(
        "你是车型成本工程师。根据资料回答，引用要写 [编号]。\n{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}问题：{{ query }}")]))
    p.add_component("llm", RMockChatGenerator(responses=[ANSWER]))
    p.add_component("answer", RAnswerBuilder(reference_pattern=r"\[(\d+)\]"))
    p.connect("q_embed.embedding", "emb_ret.query_embedding")
    p.connect("emb_ret.documents", "joiner.documents")
    p.connect("bm25_ret.documents", "joiner.documents")
    p.connect("joiner.documents", "prompt.documents")
    p.connect("prompt.prompt", "llm.messages")
    p.connect("llm.replies", "answer.replies")
    p.connect("joiner.documents", "answer.documents")
    return p, store, written


def summarize(label: str, out: dict) -> None:
    ans = out["answer"]["answers"][0]
    kv(f"{label} 命中文档 id", [d.id for d in ans.documents])
    kv(f"{label} 答案文本", ans.data)
    kv(f"{label} 引用编号 source_index", [d.meta.get("source_index") for d in ans.documents])


def main() -> None:
    section("1. mini 侧：7 个组件 + 6 条连线")
    p, store, written = build_mini()
    kv("写入文档数", written)
    kv("组件数 / 连线数", (len(list(p.walk())), len(p._edges)))
    out = p.run({"q_embed": {"text": QUERY}, "bm25_ret": {"query": QUERY}, "prompt": {"query": QUERY}, "answer": {"query": QUERY}})
    summarize("mini", out)

    section("2. 真实侧（haystack 3.6.0）并排")
    if real_available():
        rp, rstore, rwritten = build_real()
        kv("真实侧写入文档数", rwritten)
        rout = rp.run({"q_embed": {"text": QUERY}, "bm25_ret": {"query": QUERY}, "prompt": {"query": QUERY}, "answer": {"query": QUERY}})
        summarize("real", rout)
    else:
        kv("真实侧", "未安装 haystack-ai（仅跑 mini 侧）")

    section("3. 小结")
    kv("管道输入端口", sorted(k for v in p.inputs().values() for k in v))
    kv("管道叶子输出端口", sorted(p.outputs().keys()))
    kv("断言：答案带了 1 篇被引用文档", len(out["answer"]["answers"][0].documents) == 1)
    kv("断言：被引文档 referenced=True", all(d.meta.get("referenced") for d in out["answer"]["answers"][0].documents))


if __name__ == "__main__":
    main()