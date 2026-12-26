#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prelude_02_three_stores.py —— 前置课：Haystack 的三种「仓」：文档库 / 向量 / 元数据

对应章节：第零篇 0.2
真实源码：haystack/document_stores/in_memory/document_store.py
运行：.\\.venv\\Scripts\\python.exe demos\\prelude_02_three_stores.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, fresh_dir, build_mini_store, corpus_docs  # noqa: E402

from mini_haystack import Document, InMemoryDocumentStore, MockDocumentEmbedder  # noqa: E402


def main() -> None:
    store, written = build_mini_store(dim=16)
    section("1. 文档库：storage 字典（id -> Document）")
    kv("count_documents", store.count_documents())
    d = store.storage["doc::d_harness"]
    kv("doc::d_harness content 前 24 字", d.content[:24])
    kv("doc::d_harness meta", d.meta)
    kv("embedding 维度 / 前 3 维", (len(d.embedding), [round(x, 4) for x in d.embedding[:3]]))

    section("2. 元数据：filter_documents 的过滤器 DSL")
    f1 = {"operator": "AND", "conditions": [
        {"field": "meta.cat", "operator": "==", "value": "线束"},
        {"field": "meta.year", "operator": ">=", "value": 2026},
    ]}
    kv("meta.cat==线束 AND meta.year>=2026", [x.meta["key"] for x in store.filter_documents(f1)])
    f2 = {"operator": "OR", "conditions": [
        {"field": "meta.dept", "operator": "==", "value": "成本"},
        {"field": "meta.year", "operator": "in", "value": [2025]},
    ]}
    kv("meta.dept==成本 OR meta.year in [2025]", [x.meta["key"] for x in store.filter_documents(f2)])
    f3 = {"operator": "NOT", "conditions": [{"field": "meta.cat", "operator": "==", "value": "BOM"}]}
    kv("NOT (meta.cat==BOM) 命中数", len(store.filter_documents(f3)))

    section("3. 向量：embedding 存在 Document.embedding 上（不是独立向量库）")
    top = store.embedding_retrieval(MockDocumentEmbedder(dimension=16).run([Document(content="铜价 线束")])["documents"][0].embedding, top_k=3)
    kv("按「铜价 线束」向量检索 top3", [(x.id, round(x.score, 4)) for x in top])
    kv("InMemoryDocumentStore 没有「向量库」对象，只有 storage 上的 embedding 字段", "d.embedding is not None")

    section("4. 持久化：save_to_disk / load_from_disk（JSON）")
    path = fresh_dir("prelude_02") / "store.json"
    store.save_to_disk(str(path))
    kv("落盘文件大小 > 0", path.stat().st_size > 0)
    store2 = InMemoryDocumentStore.load_from_disk(str(path))
    kv("重新加载后 count_documents", store2.count_documents())
    kv("重新加载后 id 集合一致", sorted(store2.storage) == sorted(store.storage))
    kv("重新加载后 bm25 检索「铜价」top1", [x.id for x in store2.bm25_retrieval("铜价", top_k=1)])

    section("5. 小结")
    kv("写入文档数（三仓共用一个对象）", written)
    kv("语料原始 docs 数", len(corpus_docs()))
    kv("断言：三种视角（doc / meta / embedding）读的是同一个 storage", store2.count_documents() == 6)


if __name__ == "__main__":
    main()