#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_10_persist.py —— 第 10 章 StorageContext 与持久化：落盘、重载、KVStore

对应章节：第 10 章（RAG 组成 5 · 存储与持久化）
真实源码：
  llama_index/core/storage/storage_context.py（StorageContext.persist / from_defaults）
  llama_index/core/storage/docstore/simple_docstore.py（SimpleDocumentStore）
  llama_index/core/storage/index_store/simple_index_store.py（SimpleIndexStore）
  llama_index/core/vector_stores/simple.py（SimpleVectorStore）
  llama_index/core/storage/kvstore/simple_kvstore.py（SimpleKVStore）
mini 模块：mini_llamaindex/stores.py（StorageContext / SimpleDocumentStore / SimpleIndexStore / SimpleVectorStore / SimpleKVStore）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_10_persist.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, fresh_dir, section, kv  # noqa: E402

from llama_index.core import (  # noqa: E402
    Settings,
    VectorStoreIndex,
    StorageContext,
    load_index_from_storage,
)
from llama_index.core.schema import Document  # noqa: E402
from llama_index.core.storage.kvstore.simple_kvstore import SimpleKVStore  # noqa: E402

import mini_llamaindex as m  # noqa: E402

QUERY = "铜价上涨对线束成本的影响"


def real_docs():
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS[:4]]


def mini_docs():
    return [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS[:4]]


def top_pairs(resp):
    return [(round(n.score, 4), n.node.ref_doc_id) for n in resp.source_nodes]


def main() -> None:
    section("1. 真实侧：persist 落盘 → 重载 → 查询一致")
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答")
    ridx = VectorStoreIndex.from_documents(real_docs(), embed_model=Settings.embed_model)
    r_before = top_pairs(ridx.as_query_engine(similarity_top_k=2).query(QUERY))

    r_dir = fresh_dir("demo_10_real")
    ridx.storage_context.persist(str(r_dir))
    r_files = sorted(os.listdir(r_dir))
    kv("落盘文件", r_files)

    r_ctx2 = StorageContext.from_defaults(persist_dir=str(r_dir))
    ridx2 = load_index_from_storage(r_ctx2, embed_model=Settings.embed_model)
    r_after = top_pairs(ridx2.as_query_engine(similarity_top_k=2).query(QUERY))
    kv("重载前 top", r_before)
    kv("重载后 top", r_after)
    kv("重载前后分数一致", r_before == r_after)

    section("2. mini 侧：persist 落盘 → 重载 → 查询一致")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答")
    midx = m.VectorStoreIndex.from_documents(mini_docs(), embed_model=m.Settings.embed_model)
    m_before = top_pairs(midx.as_query_engine(similarity_top_k=2).query(QUERY))

    m_dir = fresh_dir("demo_10_mini")
    midx.storage_context.persist(str(m_dir))
    m_files = sorted(os.listdir(m_dir))
    kv("落盘文件", m_files)

    m_ctx2 = m.StorageContext.from_persist_dir(str(m_dir))
    midx2 = m.VectorStoreIndex(storage_context=m_ctx2, embed_model=m.Settings.embed_model)
    midx2.index_struct = m_ctx2.index_store.index_structs()[0]
    m_after = top_pairs(midx2.as_query_engine(similarity_top_k=2).query(QUERY))
    kv("重载前 top", m_before)
    kv("重载后 top", m_after)
    kv("重载前后分数一致", m_before == m_after)

    section("3. SimpleKVStore 落盘与读回（两条轨道）")
    r_kv = SimpleKVStore()
    r_kv.put("cost_key", {"part": "线束", "unit": 12.5})
    r_kv_dir = fresh_dir("demo_10_kv_real")
    r_kv.persist(str(Path(r_kv_dir) / "kv.json"))
    r_kv2 = SimpleKVStore.from_persist_path(str(Path(r_kv_dir) / "kv.json"))
    kv("真实 KVStore 读回", r_kv2.get("cost_key"))

    m_kv = m.SimpleKVStore()
    m_kv.put("cost_key", {"part": "线束", "unit": 12.5})
    m_kv_dir = fresh_dir("demo_10_kv_mini")
    m_kv.persist(str(Path(m_kv_dir) / "kv.json"))
    m_kv2 = m.SimpleKVStore.from_persist_path(str(Path(m_kv_dir) / "kv.json"))
    kv("mini KVStore 读回", m_kv2.get("cost_key"))

    section("4. 对照小结")
    kv("一致性 重载后 top1 real=mini", r_after[0] == m_after[0])
    kv("一致性 KVStore 读回值相等", r_kv2.get("cost_key") == m_kv2.get("cost_key"))
    kv("已知差异", "真实 persist 写出 5 个文件（含 default__vector_store / image__vector_store / graph_store），"
                 "mini 写 4 个 json；真实经 load_index_from_storage(StorageContext.from_defaults(persist_dir=...)) 重载，"
                 "mini 内核无独立加载入口，重载后需把 index_struct 挂回索引对象")


if __name__ == "__main__":
    main()
