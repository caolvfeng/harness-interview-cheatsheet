# -*- coding: utf-8 -*-
"""第 6 章 索引与写入 —— 从 build_fixture() 出发，打印每条 chunk 的 vector 维度（64）、
倒排覆盖 token 数、重复写入幂等（同 id 覆盖）、删文档后 count 与倒排变化、
doc/kb 的 chunk_num/token_num 统计同步。

真实锚点：internal/engine（向量索引与全文倒排写入、删除回收、统计）、internal/service
（embedding 模型驱动）；commit 229eb4dc。本案例离线确定性运行：无随机、无时间、按 id 排序。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import DEFAULT_DIM, tokenize


def inverted_coverage(chunk) -> int:
    return len(set(tokenize(chunk.content)))


def main() -> None:
    fixture = S.build_fixture()
    db, kb, engine = fixture.db, fixture.kb, fixture.engine

    print(S.section("6.1 索引写入：向量维度与倒排 token 覆盖"))
    rows = []
    for chunk in sorted(fixture.chunks, key=lambda c: c.id):
        rows.append({
            "chunk_id": chunk.id, "doc_name": chunk.doc_name,
            "vector_dim": len(chunk.vector), "tokens": chunk.tokens,
            "inverted_tokens": inverted_coverage(chunk),
        })
    for row in rows:
        print(S.kv("chunk", row))
    print(S.kv("default_dim", DEFAULT_DIM))
    print(S.kv("engine_count", engine.count()))
    print(S.kv("engine_stats", engine.stats()))

    print(S.section("6.2 重复写入幂等：同 id 覆盖，chunk 总数不变"))
    before = engine.count()
    engine.index_chunks(fixture.chunks)
    after = engine.count()
    print(S.kv("idempotent", {"count_before": before, "count_after": after,
                              "overwrite": before == after}))

    print(S.section("6.3 删除文档：引擎 count 与倒排回收"))
    victim_key = fixture.chunks[0].doc_name
    victim = fixture.docs[victim_key]
    inv_before = len(engine._inverted)
    count_before = engine.count()
    engine.delete_by_doc(victim.id)
    db.delete_chunks(victim.id)
    print(S.kv("deleted_doc", {"id": victim.id, "name": victim.name}))
    print(S.kv("after_delete", {"count_before": count_before, "count_after": engine.count(),
                                "inverted_terms_before": inv_before,
                                "inverted_terms_after": len(engine._inverted)}))
    print(S.kv("engine_stats", engine.stats()))

    print(S.section("6.4 文档与知识库统计同步"))
    remaining = sorted(fixture.docs.values(), key=lambda d: d.id)
    doc_stats = [{"id": d.id, "name": d.name, "chunk_count": d.chunk_count,
                  "token_count": d.token_count} for d in remaining]
    print(S.kv("doc_stats", doc_stats))
    print(S.kv("kb_stats", {"id": kb.id, "chunk_num": kb.chunk_num, "token_num": kb.token_num}))
    print(S.kv("db_stats", db.stats()))


if __name__ == "__main__":
    main()
