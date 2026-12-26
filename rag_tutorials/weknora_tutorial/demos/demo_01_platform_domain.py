# -*- coding: utf-8 -*-
"""第 1 章 平台架构与领域对象 —— 建租户/知识库/文档/分块/会话，打印领域对象字段，
并给出「存储分工」表：业务实体落仓储、倒排与向量落索引、原文件落对象存储（mini 用内存镜像）。

真实锚点：
- Tenant：``internal/types/tenant.go#L86-L115``；
- KnowledgeBase 类型：``internal/types/knowledgebase.go#L27-L30``；
- Knowledge：``internal/types/knowledge.go#L169-L200``；
- Chunk：``internal/types/chunk.go#L132-L175``；
- Session：``internal/types/session.go#L89-L118``。
mini 模块：mini_weknora/{entities,store,index,chunker}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import KBType, ModelSpec, RetrievalConfig


def main() -> None:
    fx = S.make_store()
    kb = S.make_kb(fx.store, fx.tenant_a.id, "制度知识库", KBType.DOCUMENT.value,
                   creator_id=fx.contributor.id, description="第 1 章演示知识库")
    result = S.ingest_policy(fx.store, kb, "travel_expense", index=S.make_index(),
                              embedder=S.make_embedder())
    knowledge = result["knowledge"]
    chunks = result["chunks"]

    print(S.section("1.1 领域对象：租户 / 知识库 / 文档"))
    print(S.kv("tenant", {"id": fx.tenant_a.id, "name": fx.tenant_a.name,
                          "description": fx.tenant_a.description}))
    print(S.kv("kb", {"id": kb.id, "tenant_id": kb.tenant_id, "name": kb.name,
                      "type": kb.type, "creator_id": kb.creator_id,
                      "embedding_model_id": kb.embedding_model_id}))
    print(S.kv("knowledge", {"id": knowledge.id, "tenant_id": knowledge.tenant_id,
                             "kb_id": knowledge.kb_id, "name": knowledge.name,
                             "source_type": knowledge.source_type, "deleted": knowledge.deleted}))

    print(S.section("1.2 领域对象：分块 Chunk"))
    print(S.kv("chunk_count", len(chunks)))
    print(S.kv("chunks", S.chunks_brief(chunks)))

    print(S.section("1.3 领域对象：模型条目与会话"))
    spec = ModelSpec(kind="chat", name="scripted-chat", provider="generic", model_id="scripted-1")
    print(S.kv("model_spec", {"kind": spec.kind, "name": spec.name,
                              "provider": spec.provider, "model_id": spec.model_id}))
    sess = fx.store.create_session(fx.tenant_a.id, fx.contributor.id, [kb.id], "制度咨询")
    print(S.kv("session", {"id": sess.id, "tenant_id": sess.tenant_id, "user_id": sess.user_id,
                           "kb_ids": sess.kb_ids, "title": sess.title}))

    print(S.section("1.4 存储分工表（真实侧分工，mini 为内存镜像）"))
    storage_map = [
        {"layer": "业务实体（Tenant/KB/Knowledge/Session/Member）",
         "real_store": "PostgreSQL / ParadeDB 业务表，仓储 internal/application/repository/",
         "mini_store": "MemoryStore 内存 dict，按 tenant_id 隔离"},
        {"layer": "全文倒排 + 向量",
         "real_store": "ParadeDB BM25 + pgvector / Milvus / ES 等检索后端",
         "mini_store": "HybridIndex 内存倒排词表 + 64 维哈希向量"},
        {"layer": "原文件与对象",
         "real_store": "对象存储 local/minio/cos/tos/s3/oss/ks3/obs 共 8 种",
         "mini_store": "不落盘，文本直接存在 Knowledge/Chunk 字段"},
        {"layer": "任务与审计",
         "real_store": "DB pending ops + asynq 队列；审计 append-only 表",
         "mini_store": "TaskQueue / AuditLogger 内存结构"},
    ]
    for row in storage_map:
        print(S.kv("row", row))

    print(S.section("1.5 知识库类型枚举（真实取值 document/faq/wiki）"))
    print(S.kv("kb_types", [KBType.DOCUMENT.value, KBType.FAQ.value, KBType.WIKI.value]))


if __name__ == "__main__":
    main()
