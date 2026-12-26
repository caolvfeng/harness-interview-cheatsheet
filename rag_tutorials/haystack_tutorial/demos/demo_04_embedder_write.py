#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_04_embedder_write.py —— 第 4 章 嵌入与写入：MockDocumentEmbedder + DocumentWriter

对应章节：第 4 章（Embedder 与写入）
真实源码：haystack/components/embedders/mock_utils.py、mock_document_embedder.py、mock_text_embedder.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_04_embedder_write.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_docs, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    Document, DocumentWriter, InMemoryDocumentStore, InMemoryEmbeddingRetriever,
    MockDocumentEmbedder, MockTextEmbedder,
)


def main() -> None:
    docs = corpus_docs()
    section("1. MockDocumentEmbedder：确定性伪随机（sha256 前 8 字节作 seed）")
    emb = MockDocumentEmbedder(dimension=16, model="mock-16d")
    res = emb.run(documents=docs)
    embedded = res["documents"]
    kv("向量维度", len(embedded[0].embedding))
    kv("doc::d_harness 前 4 维", [round(x, 4) for x in embedded[0].embedding[:4]])
    kv("向量 L2 范数", round(sum(x * x for x in embedded[0].embedding) ** 0.5, 6))
    kv("meta（模型名 + 估算用量）", res["meta"])
    again = emb.run(documents=[docs[0]])["documents"][0].embedding
    kv("同文本两次嵌入完全相等", again == embedded[0].embedding)
    kv("原文档未被就地修改（返回的是替换后的新对象）", docs[0].embedding is None)

    section("2. 影响「嵌入什么文本」的三个开关：prefix / suffix / meta_fields_to_embed")
    plain = MockDocumentEmbedder(dimension=16).run(documents=[docs[0]])["documents"][0].embedding
    with_prefix = MockDocumentEmbedder(dimension=16, prefix="passage: ", suffix=" [end]").run(documents=[docs[0]])["documents"][0].embedding
    with_meta = MockDocumentEmbedder(dimension=16, meta_fields_to_embed=["cat"], embedding_separator=" | ").run(documents=[docs[0]])["documents"][0].embedding
    kv("prefix/suffix 改变向量", with_prefix != plain)
    kv("meta_fields_to_embed 改变向量（cat=线束 拼到了正文前）", with_meta != plain)
    kv("同参数同文本仍相等", MockDocumentEmbedder(dimension=16).run(documents=[docs[0]])["documents"][0].embedding == plain)

    section("3. MockTextEmbedder：查询侧（与文档侧同算法，无 meta 拼接时文本相同则向量相同）")
    q1 = MockTextEmbedder(dimension=16, model="mock-16d").run(text=docs[0].content)
    kv("查询嵌入 == 文档嵌入", q1["embedding"] == embedded[0].embedding)
    kv("查询侧 meta", q1["meta"])
    try:
        MockDocumentEmbedder(embedding=[1.0], embedding_fn=lambda t: [1.0])
    except ValueError as e:
        kv("embedding 与 embedding_fn 互斥报错", str(e))

    section("4. DocumentWriter 写入 + embedding_retrieval 检索")
    store = InMemoryDocumentStore(embedding_similarity_function="dot_product")
    writer = DocumentWriter(store)
    kv("documents_written", writer.run(documents=embedded)["documents_written"])
    kvs = store.storage[docs[0].id]
    kv("写入后 storage 里的 embedding 维度", len(kvs.embedding))
    qvec = MockTextEmbedder(dimension=16).run(text="铜价 线束 报价")["embedding"]
    hits_unscaled = store.embedding_retrieval(qvec, top_k=3, scale_score=False)
    hits_scaled = store.embedding_retrieval(qvec, top_k=3, scale_score=True)
    kv("dot_product 原始分 top3", [(d.id, round(d.score, 4)) for d in hits_unscaled])
    kv("dot_product scale_score=True（expit(score/100)）top3", [(d.id, round(d.score, 4)) for d in hits_scaled])
    kv("返回文档默认不带 embedding", hits_unscaled[0].embedding is None)
    ret = InMemoryEmbeddingRetriever(document_store=store, top_k=3, return_embedding=True)
    kv("retriever.return_embedding=True 时带 embedding", len(ret.run(query_embedding=qvec)["documents"][0].embedding))

    section("5. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.embedders import MockDocumentEmbedder as RMockDoc, MockTextEmbedder as RMockTxt
        from haystack.components.writers import DocumentWriter as RWriter
        from haystack.document_stores.in_memory import InMemoryDocumentStore as RStore

        rdocs = [RDocument(content=d.content, id=d.id, meta=dict(d.meta)) for d in docs]
        rres = RMockDoc(dimension=16, model="mock-16d").run(documents=rdocs)
        kv("断言：6 条文档向量逐一相等", [d.embedding for d in rres["documents"]] == [d.embedding for d in embedded])
        kv("断言：meta（model/usage）相等", rres["meta"] == res["meta"])
        rq = RMockTxt(dimension=16, model="mock-16d").run(text=docs[0].content)
        kv("断言：查询向量相等", rq["embedding"] == q1["embedding"])
        rstore = RStore(embedding_similarity_function="dot_product")
        RWriter(document_store=rstore).run(documents=rres["documents"])
        rqvec = RMockTxt(dimension=16).run(text="铜价 线束 报价")["embedding"]
        rhits = rstore.embedding_retrieval(rqvec, top_k=3, scale_score=False)
        kv("断言：真实侧 top3 与 mini 侧同 id 同分", [(d.id, round(d.score, 4)) for d in rhits] == [(d.id, round(d.score, 4)) for d in hits_unscaled])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：16 维单位向量", abs(sum(x * x for x in embedded[0].embedding) ** 0.5 - 1.0) < 1e-9)
    kv("断言：写入 6 条", store.count_documents() == 6)
    kv("断言：scale 后分数在 0–1 之间", all(0.0 < d.score < 1.0 for d in hits_scaled))


if __name__ == "__main__":
    main()