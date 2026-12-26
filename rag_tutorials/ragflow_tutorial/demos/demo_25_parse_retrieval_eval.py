# -*- coding: utf-8 -*-
"""第 25 章 解析与检索评测 —— hit@k / recall@k / MRR / parse_quality / chunk_coverage。

真实锚点：internal/observability 与评测脚本（检索命中、召回、忠实度等离线指标）；
commit 229eb4dc。先给手算小例子核对指标口径，再在 mini 内存知识库上跑真实检索结果。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    chunk_coverage,
    hit_at_k,
    mrr,
    parse_document,
    parse_quality,
    recall_at_k,
)


def demo_handcalc() -> None:
    print(S.section("25.1 手算小例子：核对 hit@k / recall@k / MRR 口径"))
    rows = [
        {
            "label": "黄金块命中排名 2",
            "gold": ["chunk-0002"],
            "retrieved": ["chunk-0001", "chunk-0002", "chunk-0003"],
            "k": 3,
        },
        {
            "label": "两个黄金块 Top3 全部召回",
            "gold": ["chunk-0001", "chunk-0003"],
            "retrieved": ["chunk-0002", "chunk-0001", "chunk-0003"],
            "k": 3,
        },
        {
            "label": "黄金块未进入 Top2",
            "gold": ["chunk-0009"],
            "retrieved": ["chunk-0002", "chunk-0007"],
            "k": 2,
        },
    ]
    for row in rows:
        gold = set(row["gold"])
        k = row["k"]
        result = {
            "label": row["label"],
            "hit_at_k": hit_at_k(gold, row["retrieved"], k),
            "recall_at_k": recall_at_k(gold, row["retrieved"], k),
            "mrr": mrr(gold, row["retrieved"]),
        }
        print(S.kv("case", result))


def demo_real_retrieval() -> None:
    print(S.section("25.2 真实检索评测：3 条查询在成本工程知识库上的指标"))
    fixture = S.build_fixture()
    kb_id = fixture.kb.id
    queries = [
        ("线束 铜价 季度调价", "d_harness"),
        ("铝合金 冲压件 轻量化", "d_alum"),
        ("碳酸锂 动力电池 成本预测", "d_pred"),
    ]
    table = []
    for query, gold_key in queries:
        hits = fixture.engine.search(query, [kb_id], top_k=5)
        retrieved = [c.id for c, _ in hits]
        gold = set(fixture.chunk_ids(gold_key))
        table.append({
            "query": query,
            "gold_doc": gold_key,
            "retrieved": retrieved,
            "hit_at_3": hit_at_k(gold, retrieved, 3),
            "recall_at_3": recall_at_k(gold, retrieved, 3),
            "mrr": mrr(gold, retrieved),
        })
    for row in table:
        print(S.kv("row", row))


def demo_parse_and_coverage() -> None:
    print(S.section("25.3 解析质量（顺序一致比例）与分块覆盖"))
    sample = (
        "# 报价说明\n"
        "| 料号 | 单价 |\n"
        "| A-01 | 12.5 |\n"
        "线束单价随铜价按季度调价。"
    )
    parsed = parse_document(sample)
    parsed_types = [block.type for block in parsed.blocks]
    gold_types = ["title", "table", "text"]
    print(S.kv("parse_quality", {
        "gold_types": gold_types,
        "parsed_types": parsed_types,
        "score": parse_quality(gold_types, parsed_types),
    }))

    fixture = S.build_fixture()
    doc = fixture.doc_of("d_harness")
    chunks_text = [c.content for c in fixture.chunks_of("d_harness")]
    doc_text = fixture.db.document_content(doc.id)
    print(S.kv("chunk_coverage", {
        "doc": doc.name,
        "chunks": len(chunks_text),
        "coverage": chunk_coverage(chunks_text, doc_text),
    }))


def main() -> None:
    demo_handcalc()
    demo_real_retrieval()
    demo_parse_and_coverage()


if __name__ == "__main__":
    main()
