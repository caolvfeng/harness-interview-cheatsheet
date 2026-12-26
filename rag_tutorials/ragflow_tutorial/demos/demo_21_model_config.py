# -*- coding: utf-8 -*-
"""第 21 章 模型与配置管理：演示 db.register_model 注册 chat / embedding / rerank 三类模型，
list_models(tenant_id) 租户隔离，ModelConfig.masked() 密钥掩码，enabled=False 的停用处理，
以及 version 字段留存。

真实锚点：internal/entity/tenant_model.go（commit 229eb4dc，租户模型绑定实体）与
internal/entity/tenant_model_provider.go（模型供应商）；模型驱动装配在 internal/service。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import MemoryDB


def _brief(model) -> dict:
    return {
        "model_id": model.model_id,
        "provider": model.provider,
        "model_name": model.model_name,
        "kind": model.kind,
        "version": model.version,
        "enabled": model.enabled,
        "masked_key": model.masked(),
    }


def main() -> None:
    db = MemoryDB()
    t_a = db.create_tenant("成本工程部")
    t_b = db.create_tenant("外部供应商")

    print(S.section("注册 chat / embedding / rerank 模型"))
    m_chat = db.register_model(
        t_a.id, "openai", "gpt-4o-mini", kind="chat",
        api_key="sk-abcdef1234567890", base_url="https://api.example.com/v1", version="2026-12")
    m_emb = db.register_model(
        t_a.id, "local", "bge-m3", kind="embedding", api_key="", version="v1")
    m_rerank = db.register_model(
        t_a.id, "local", "bge-reranker-v2", kind="rerank",
        api_key="sk-rerank-key-9988", version="v2")
    m_b = db.register_model(t_b.id, "local", "external-chat", kind="chat",
                            api_key="sk-bbbb", version="v1")

    print(S.section("list_models 租户隔离"))
    print(S.kv("models_tenant_a", [_brief(m) for m in db.list_models(t_a.id)]))
    print(S.kv("models_tenant_b", [_brief(m) for m in db.list_models(t_b.id)]))

    print(S.section("密钥掩码 masked()"))
    print(S.kv("long_key", m_chat.masked()))
    print(S.kv("empty_key", m_emb.masked()))
    print(S.kv("short_key", m_b.masked()))

    print(S.section("停用模型 enabled=False 与 version 留存"))
    m_rerank.enabled = False
    print(S.kv("rerank_disabled", _brief(db.get_model(m_rerank.model_id))))
    print(S.kv("chat_version", db.get_model(m_chat.model_id).version))
    print(S.kv("embedding_version", db.get_model(m_emb.model_id).version))

    print(S.section("按 kind 归类"))
    kinds = sorted(m.kind for m in db.list_models(t_a.id))
    print(S.kv("tenant_a_kinds", kinds))
    print(S.kv("db_stats", db.stats()))


if __name__ == "__main__":
    main()
