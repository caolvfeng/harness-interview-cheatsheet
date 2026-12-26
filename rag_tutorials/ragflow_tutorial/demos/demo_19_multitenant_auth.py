# -*- coding: utf-8 -*-
"""第 19 章 多租户与权限：演示两个租户各自的知识库 / 文档 / 分块互不可见——
get_knowledgebase 跨租户 PermissionDeniedError、list_chunks(tenant_id=) 按租户过滤、
get_document 跨租户拒绝；资源不存在走 NotFoundError；并查看 Tenant.api_key 形态与 db.stats()。

真实锚点：internal/entity/tenant.go（commit 229eb4dc，租户实体）、
internal/permission/dataset_access.go（数据集访问鉴权）、internal/dao/api_token.go
（API Token 仓储）；mini 的 Tenant.api_key 为 API Token 占位，真实 Tenant 实体不含该字段。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import MemoryDB, MemoryDocEngine, RagFlowError


def _capture(fn) -> dict:
    try:
        fn()
        return {"raised": None}
    except RagFlowError as exc:
        return {"raised": type(exc).__name__, "message": str(exc)}


def main() -> None:
    db = MemoryDB()
    engine = MemoryDocEngine()

    t_a = db.create_tenant("成本工程部")
    t_b = db.create_tenant("外部供应商")
    kb_a = db.create_knowledgebase(t_a.id, "内部知识库")
    kb_b = db.create_knowledgebase(t_b.id, "外部知识库")

    _, chunks_a = S.ingest_doc(db, engine, t_a.id, kb_a.id, "d_harness", S.COST_CORPUS[0]["text"])
    _, chunks_b = S.ingest_doc(db, engine, t_b.id, kb_b.id, "d_logi", S.COST_CORPUS[5]["text"])
    doc_a = db.list_documents(kb_a.id, t_a.id)[0]
    doc_b = db.list_documents(kb_b.id, t_b.id)[0]

    print(S.section("租户 API Key 形态"))
    print(S.kv("tenant_a", {"id": t_a.id, "name": t_a.name, "api_key": t_a.api_key}))
    print(S.kv("tenant_b", {"id": t_b.id, "name": t_b.name, "api_key": t_b.api_key}))

    print(S.section("跨租户访问被拒（PermissionDeniedError）"))
    print(S.kv("kb_cross", _capture(lambda: db.get_knowledgebase(kb_a.id, t_b.id))))
    print(S.kv("doc_cross", _capture(lambda: db.get_document(doc_a.id, t_b.id))))

    print(S.section("资源不存在（NotFoundError）"))
    print(S.kv("kb_missing", _capture(lambda: db.get_knowledgebase("kb-9999", t_a.id))))
    print(S.kv("doc_missing", _capture(lambda: db.get_document("doc-9999", t_a.id))))

    print(S.section("list_chunks 按 tenant_id 过滤"))
    chunks_a_ids = [c.id for c in db.list_chunks(tenant_id=t_a.id)]
    chunks_b_ids = [c.id for c in db.list_chunks(tenant_id=t_b.id)]
    print(S.kv("chunks_tenant_a", chunks_a_ids))
    print(S.kv("chunks_tenant_b", chunks_b_ids))
    print(S.kv("isolated", sorted(set(chunks_a_ids) & set(chunks_b_ids))))

    print(S.section("知识库列表隔离与全局统计"))
    print(S.kv("kbs_tenant_a", [k.name for k in db.list_knowledgebases(t_a.id)]))
    print(S.kv("kbs_tenant_b", [k.name for k in db.list_knowledgebases(t_b.id)]))
    print(S.kv("chunk_count_a", len(chunks_a)))
    print(S.kv("chunk_count_b", len(chunks_b)))
    print(S.kv("db_stats", db.stats()))


if __name__ == "__main__":
    main()
