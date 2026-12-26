# -*- coding: utf-8 -*-
"""第 1 章 全栈架构与领域对象 —— 展示 Tenant / Knowledgebase / Document / Chunk /
Conversation / ModelConfig 的字段、new_id 编号规则、TaskStatus 与 ParserType 枚举取值，
以及 MemoryDB 全局统计。

真实锚点：internal/entity/dataset.go（知识库/文档状态）、internal/entity/document.go、
internal/entity/tenant.go、internal/entity/tenant_model.go；commit 229eb4dc。
本案例离线确定性运行：无随机、无时间、枚举先排序。
"""
import sys
from dataclasses import fields
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    MemoryDB,
    ModelConfig,
    ParserType,
    TaskStatus,
    chunk_document,
    new_id,
    parse_document,
)


def field_names(dc: object) -> list[str]:
    return [f.name for f in fields(dc)]


def main() -> None:
    db = MemoryDB()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "成本库", description="成本工程虚构语料")
    doc = db.add_document(kb.id, tenant.id, "d_bom", "BOM 成本测算：电子电器占比 35%。",
                          parser_id="naive")
    task = db.create_task(doc.id, from_page=0, to_page=100000000, task_type="parse")
    conv = db.create_conversation(tenant.id, [kb.id], dialog_id="default")
    model = db.register_model(tenant.id, "local", "bge-m3", kind="embedding",
                              api_key="sk-abcdef123456", version="v1")

    parsed = parse_document(db.document_content(doc.id))
    chunks = chunk_document(doc, parsed)
    db.add_chunks(kb.id, doc.id, chunks)

    print(S.section("1.1 领域对象字段清单（dataclass 字段名与真实 Go 结构体对齐）"))
    for label, obj in [
        ("Tenant", tenant), ("Knowledgebase", kb), ("Document", doc), ("Task", task),
        ("Chunk", chunks[0] if chunks else None), ("Conversation", conv), ("ModelConfig", model),
    ]:
        if obj is None:
            continue
        print(S.kv(label, {"fields": field_names(obj)}))

    print(S.section("1.2 new_id 编号规则（4 位零填充，按前缀各自递增）"))
    print(S.kv("new_id", {
        "tenant": new_id("tenant", 1), "kb": new_id("kb", 1), "doc": new_id("doc", 1),
        "task": new_id("task", 1), "chunk": new_id("chunk", 1), "conv": new_id("conv", 1),
        "model": new_id("model", 1),
    }))

    print(S.section("1.3 TaskStatus 枚举（真实来源 internal/entity/dataset.go:69-79）"))
    status_rows = sorted(({"name": m.name, "value": m.value} for m in TaskStatus),
                         key=lambda r: r["value"])
    print(S.kv("TaskStatus", status_rows))

    print(S.section("1.4 ParserType 枚举（真实来源 internal/entity/dataset.go:52-66）"))
    parser_rows = sorted(({"name": m.name, "value": m.value} for m in ParserType),
                         key=lambda r: r["value"])
    print(S.kv("ParserType", parser_rows))

    print(S.section("1.5 对象实例关键字段值"))
    print(S.kv("tenant", {"id": tenant.id, "name": tenant.name, "api_key": tenant.api_key}))
    print(S.kv("knowledgebase", {
        "id": kb.id, "tenant_id": kb.tenant_id, "name": kb.name,
        "chunk_method": kb.chunk_method, "embedding_model": kb.embedding_model,
        "doc_num": kb.doc_num, "chunk_num": kb.chunk_num, "token_num": kb.token_num,
    }))
    print(S.kv("document", {
        "id": doc.id, "kb_id": doc.kb_id, "tenant_id": doc.tenant_id, "name": doc.name,
        "parser_id": doc.parser_id, "status": doc.status, "chunk_count": doc.chunk_count,
    }))
    print(S.kv("conversation", {"id": conv.id, "tenant_id": conv.tenant_id,
                                "kb_ids": conv.kb_ids, "dialog_id": conv.dialog_id}))
    print(S.kv("model", {"id": model.model_id, "provider": model.provider,
                         "model_name": model.model_name, "kind": model.kind,
                         "masked_key": ModelConfig.masked(model)}))

    print(S.section("1.6 MemoryDB 全局统计"))
    print(S.kv("stats", db.stats()))


if __name__ == "__main__":
    main()
