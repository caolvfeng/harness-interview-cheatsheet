#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_05_index_update.py —— 第 5 章 索引更新：增量 re-embed、覆盖、删除

对应章节：第 5 章（索引更新）
真实源码：haystack/document_stores/in_memory/document_store.py（write_documents / delete_documents）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_05_index_update.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_docs, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    Document, DocumentWriter, DuplicatePolicy, InMemoryBM25Retriever, InMemoryDocumentStore,
    InMemoryEmbeddingRetriever, MockDocumentEmbedder, MockTextEmbedder,
)

QUERY = "铜价 线束 报价"


def search(store) -> list[tuple[str, float]]:
    qv = MockTextEmbedder(dimension=16).run(text=QUERY)["embedding"]
    hits = InMemoryEmbeddingRetriever(document_store=store, top_k=3).run(query_embedding=qv)["documents"]
    return [(d.id, round(d.score, 4)) for d in hits]


def main() -> None:
    docs = corpus_docs()
    emb = MockDocumentEmbedder(dimension=16)
    store = InMemoryDocumentStore()
    DocumentWriter(store, policy=DuplicatePolicy.OVERWRITE).run(documents=emb.run(documents=docs)["documents"])

    section("1. 初始索引：6 条文档 + 16 维向量")
    kv("count", store.count_documents())
    kv("初始向量检索 top3", search(store))
    kv("初始 BM25「包装 物流」top2", [(d.id, round(d.score, 4)) for d in InMemoryBM25Retriever(document_store=store, top_k=2).run(query="包装 物流")["documents"]])

    section("2. 增量更新：只重算改动那条的向量，再 OVERWRITE 写回")
    changed = Document(content="线束报价：铜价年度涨幅 12%，线束季度调价按铜价联动的 50% 传导，报价评审触发重议。",
                       id="doc::d_harness", meta={**docs[0].meta, "rev": 2})
    new_vec = emb.run(documents=[changed])["documents"][0]
    kv("增量 embedding 的 usage（只 1 条文档）", emb.run(documents=[changed])["meta"]["usage"])
    w = DocumentWriter(store, policy=DuplicatePolicy.OVERWRITE).run(documents=[new_vec])
    kv("documents_written", w["documents_written"])
    kv("count 不变", store.count_documents())
    overwrite_count = store.count_documents()
    kv("storage 里 rev=2 已生效", store.storage["doc::d_harness"].meta.get("rev"))
    kv("更新后向量检索 top3", search(store))
    kv("BM25「铜价 线束」top2（文本统计同步重建）", [(d.id, round(d.score, 4)) for d in InMemoryBM25Retriever(document_store=store, top_k=2).run(query="铜价 线束")["documents"]])

    section("3. 删除：文档与 BM25 统计一起移除")
    store.delete_documents(["doc::d_logi"])
    kv("删除 doc::d_logi 后 count", store.count_documents())
    kv("BM25「包装 物流」top3（已无 d_logi）", [d.id for d in InMemoryBM25Retriever(document_store=store, top_k=3).run(query="包装 物流")["documents"]])
    kv("向量检索不会返回已删文档", all(doc_id != "doc::d_logi" for doc_id, _ in search(store)))

    section("4. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.embedders import MockDocumentEmbedder as RMockDoc, MockTextEmbedder as RMockTxt
        from haystack.components.writers import DocumentWriter as RWriter
        from haystack.document_stores.in_memory import InMemoryDocumentStore as RStore
        from haystack.document_stores.types import DuplicatePolicy as RDup

        rstore = RStore()
        remb = RMockDoc(dimension=16)
        RWriter(document_store=rstore, policy=RDup.OVERWRITE).run(
            documents=remb.run(documents=[RDocument(content=d.content, id=d.id, meta=dict(d.meta)) for d in docs])["documents"])
        kv("真实侧初始 count", rstore.count_documents())
        rchanged = RDocument(content=changed.content, id=changed.id, meta=dict(changed.meta))
        rnew = remb.run(documents=[rchanged])["documents"][0]
        RWriter(document_store=rstore, policy=RDup.OVERWRITE).run(documents=[rnew])
        rq = RMockTxt(dimension=16).run(text=QUERY)["embedding"]
        rhits = rstore.embedding_retrieval(rq, top_k=3)
        kv("真实侧更新后 top3", [(d.id, round(d.score, 4)) for d in rhits])
        kv("断言：更新后 top3 与 mini 侧一致", [(d.id, round(d.score, 4)) for d in rhits] == search(store))
        rstore.delete_documents(["doc::d_logi"])
        kv("真实侧删除后 count 与 mini 一致", (rstore.count_documents(), store.count_documents()))
        kv("真实侧 bm25「包装 物流」top3", [d.id for d in rstore.bm25_retrieval("包装 物流", top_k=3)])
        kv("断言：两侧 BM25 结果一致", [d.id for d in rstore.bm25_retrieval("包装 物流", top_k=3)] == [d.id for d in InMemoryBM25Retriever(document_store=store, top_k=3).run(query="包装 物流")["documents"]])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("5. 小结")
    kv("断言：覆盖写后 count 保持 6", overwrite_count == 6)
    kv("断言：更新后的 d_harness 在向量检索 top3 内", "doc::d_harness" in [d for d, _ in search(store)])
    kv("断言：删除后 count 为 5", store.count_documents() == 5)


if __name__ == "__main__":
    main()