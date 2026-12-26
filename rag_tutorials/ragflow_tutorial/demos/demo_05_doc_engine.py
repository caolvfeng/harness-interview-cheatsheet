# -*- coding: utf-8 -*-
"""第 5 章 文档引擎抽象 —— MemoryDocEngine 的 index_chunks / delete_by_doc / search /
count / stats；mode=hybrid/vector/keyword 的差异与统计；filters 精确 / in / gte / lt /
未知字段；未知 mode 抛 RetrievalError。

真实锚点：internal/engine（Infinity / Elasticsearch / OpenSearch 后端抽象，向量+全文写入、
删除、过滤与召回）；commit 229eb4dc。本案例离线确定性运行：无随机、无时间、命中先排序。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    MemoryDB,
    MemoryDocEngine,
    RetrievalError,
    chunk_document,
    parse_document,
)

ITEMS = [
    {"key": "d_harness", "text": "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。"},
    {"key": "d_alum", "text": "材料选型：铝合金冲压件比钢板件轻 30% 左右，材料单价高 20%。"},
    {"key": "d_bom", "text": "BOM 成本测算：电子电器占比提升到 35%，域控制器是主要增量。"},
]


def main() -> None:
    db = MemoryDB()
    engine = MemoryDocEngine()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "成本库")
    docs = {}
    for item in ITEMS:
        doc = db.add_document(kb.id, tenant.id, item["key"], item["text"], parser_id="naive")
        parsed = parse_document(item["text"])
        chunks = chunk_document(doc, parsed, chunk_token_num=96, overlap=16)
        db.add_chunks(kb.id, doc.id, chunks)
        engine.index_chunks(chunks)
        docs[item["key"]] = doc

    print(S.section("5.1 引擎写入与全局统计"))
    print(S.kv("count", engine.count()))
    print(S.kv("stats", engine.stats()))

    print(S.section("5.2 三种检索模式对比（query=铜价）"))
    for mode in ("hybrid", "vector", "keyword"):
        hits = engine.search("铜价", [kb.id], mode=mode, top_k=5)
        print(S.kv("mode", {"mode": mode, "hits": S.hits_brief(hits)}))

    print(S.section("5.3 过滤器：精确匹配 / in / gte / lt / 未知字段"))
    harness = docs["d_harness"].id
    alum = docs["d_alum"].id
    cases = [
        ("exact_doc_id", {"doc_id": harness}),
        ("in_doc_id", {"doc_id": {"in": [harness, alum]}}),
        ("gte_tokens", {"tokens": {"gte": 8}}),
        ("lt_tokens", {"tokens": {"lt": 8}}),
        ("unknown_field", {"nonexistent": 1}),
    ]
    for label, filters in cases:
        hits = engine.search("铜价", [kb.id], filters=filters, top_k=5)
        print(S.kv("filter", {"case": label, "filters": filters,
                              "hits": [c.id for c, _ in hits]}))

    print(S.section("5.4 未知检索模式抛 RetrievalError"))
    try:
        engine.search("铜价", [kb.id], mode="semantic")
        print(S.kv("unknown_mode", {"raised": False}))
    except RetrievalError as exc:
        print(S.kv("unknown_mode", {"raised": True, "error_type": "RetrievalError",
                                    "message": str(exc)}))

    print(S.section("5.5 删除文档后 count / stats 变化"))
    engine.delete_by_doc(harness)
    db.delete_chunks(harness)
    print(S.kv("count_after_delete", engine.count()))
    print(S.kv("stats_after_delete", engine.stats()))
    print(S.kv("doc_stats", {"harness": {"chunk_count": docs["d_harness"].chunk_count,
                                          "token_count": docs["d_harness"].token_count},
                              "kb": {"chunk_num": kb.chunk_num, "token_num": kb.token_num}}))


if __name__ == "__main__":
    main()
