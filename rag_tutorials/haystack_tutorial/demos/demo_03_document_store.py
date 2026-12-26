#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_03_document_store.py —— 第 3 章 文档库：写入策略、删除、过滤与持久化

对应章节：第 3 章（InMemoryDocumentStore）
真实源码：haystack/document_stores/in_memory/document_store.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_03_document_store.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, fresh_dir, corpus_docs, real_available  # noqa: E402

from mini_haystack import Document, DuplicatePolicy, DuplicateDocumentError, InMemoryDocumentStore  # noqa: E402


def main() -> None:
    docs = corpus_docs()
    store = InMemoryDocumentStore()

    section("1. write_documents 与四种 DuplicatePolicy")
    kv("默认 policy=NONE 实际按 FAIL 处理：写入 6 条", store.write_documents(docs))
    try:
        store.write_documents([docs[0]])
    except DuplicateDocumentError as e:
        kv("重复写入（NONE/FAIL）抛 DuplicateDocumentError", str(e)[:40] + "…")
    kv("SKIP 重复写入：written=0", store.write_documents([docs[0]], policy=DuplicatePolicy.SKIP))
    d_mod = Document(content="线束报价：改写后的内容（覆盖）", id=docs[0].id, meta={"key": "d_harness", "cat": "线束"})
    kv("OVERWRITE：written=1", store.write_documents([d_mod], policy=DuplicatePolicy.OVERWRITE))
    kv("覆盖后 storage[id].content", store.storage[docs[0].id].content)
    kv("count 仍为 6", store.count_documents())

    section("2. 删除：delete_documents 同步维护 BM25 统计量")
    kv("删除前 _total_doc_len", store._total_doc_len)
    store.delete_documents([docs[5].id])
    kv("删除 doc::d_logi 后 count", store.count_documents())
    kv("删除后 _total_doc_len 变小", store._total_doc_len < 200)
    kv("查询「包装物流」不再命中已删文档", [x.id for x in store.bm25_retrieval("包装物流", top_k=3)])
    kv("删除不存在的 id 不报错", store.delete_documents(["no-such-id"]) or True)

    section("3. 过滤器：比较条件 + 逻辑条件")
    store.write_documents([docs[5]])
    f_and = {"operator": "AND", "conditions": [
        {"field": "meta.dept", "operator": "==", "value": "采购"},
        {"field": "meta.year", "operator": "==", "value": 2026},
    ]}
    kv("dept==采购 AND year==2026", sorted(x.meta["key"] for x in store.filter_documents(f_and)))
    f_or = {"operator": "OR", "conditions": [
        {"field": "meta.cat", "operator": "==", "value": "预测"},
        {"field": "checks", "operator": "==", "value": "x"},
    ]}
    kv("cat==预测 OR checks==x（checks 字段不存在，视为 None，不命中）", [x.meta["key"] for x in store.filter_documents(f_or)])
    kv("meta.cat != 线束 条数", len(store.filter_documents({"field": "meta.cat", "operator": "!=", "value": "线束"})))
    kv("meta.year < 2026 的 key", sorted(x.meta["key"] for x in store.filter_documents({"field": "meta.year", "operator": "<", "value": 2026})))
    kv("bool 与 int 不混淆：year == False 命中条数", len(store.filter_documents({"field": "meta.year", "operator": "==", "value": False})))
    try:
        store.filter_documents({"meta.cat": "线束"})
    except ValueError as e:
        kv("旧式过滤器（缺 operator/conditions/field）报错", str(e)[:52] + "…")

    section("4. update_by_filter / delete_by_filter")
    n = store.update_by_filter({"field": "meta.cat", "operator": "==", "value": "物流"}, {"reviewed": True})
    kv("update_by_filter 命中条数", n)
    kv("带 reviewed=True 的 key", [x.meta["key"] for x in store.filter_documents({"field": "meta.reviewed", "operator": "==", "value": True})])
    kv("delete_by_filter 删除 reviewed=True", store.delete_by_filter({"field": "meta.reviewed", "operator": "==", "value": True}))
    kv("删除后 count", store.count_documents())
    kv("断言：按过滤器删除后 d_logi 已不在库中", "doc::d_logi" not in store.storage)

    section("5. 持久化：save_to_disk / load_from_disk")
    path = fresh_dir("demo_03") / "store.json"
    store.save_to_disk(str(path))
    store2 = InMemoryDocumentStore.load_from_disk(str(path))
    kv("重新加载后 count", store2.count_documents())
    kv("重新加载后 bm25「铜价」top1（统计量随文档重建）", [x.id for x in store2.bm25_retrieval("铜价", top_k=1)])

    section("5b. 删除后再补回：BM25 统计随写入重建")
    store.write_documents([docs[5]], policy=DuplicatePolicy.OVERWRITE)
    kv("补回后 count", store.count_documents())
    kv("补回后 BM25「包装 物流」命中", [x.id for x in store.bm25_retrieval("包装 物流", top_k=3)])

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.document_stores.in_memory import InMemoryDocumentStore as RStore
        from haystack.document_stores.types import DuplicatePolicy as RDup

        rs = RStore()
        rs.write_documents([RDocument(content=x.content, id=x.id, meta=dict(x.meta)) for x in docs])
        kv("真实侧 count", rs.count_documents())
        rf = rs.filter_documents({"field": "meta.dept", "operator": "==", "value": "采购"})
        kv("真实侧 dept==采购", sorted(x.meta["key"] for x in rf))
        kv("真实侧 bm25「铜价 线束」top3", [x.id for x in rs.bm25_retrieval("铜价 线束", top_k=3)])
        mini_store = InMemoryDocumentStore()
        mini_store.write_documents(docs)
        mini_purchase = sorted(x.meta["key"] for x in mini_store.filter_documents({"field": "meta.dept", "operator": "==", "value": "采购"}))
        kv("断言：过滤结果与 mini 侧一致", sorted(x.meta["key"] for x in rf) == mini_purchase)
        kv("真实侧 bm25 top3 与 mini 侧一致", [x.id for x in rs.bm25_retrieval("铜价 线束", top_k=3)] == [x.id for x in mini_store.bm25_retrieval("铜价 线束", top_k=3)])
        kv("真实侧 DuplicatePolicy 枚举项", [p.name for p in RDup])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：SKIP 不改变计数、OVERWRITE 覆盖内容", store.storage[docs[0].id].content.startswith("线束报价：改写"))
    kv("断言：删除再补回后 count==6", store.count_documents() == 6)
    kv("断言：被删过的文档不会残留 BM25 统计（doc::d_logi 已重新写入）", docs[5].id in store._bm25_attr)


if __name__ == "__main__":
    main()