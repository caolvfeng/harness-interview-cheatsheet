#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_08_vector_index_build.py —— 第 8 章 VectorStoreIndex 构建管线：一次三写

对应章节：第 8 章（RAG 组成 4 · 索引编制）
真实源码：llama_index/core/indices/vector_store/base.py（VectorStoreIndex / IndexDict）
mini 模块：mini_llamaindex/indices.py（VectorStoreIndex）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_08_vector_index_build.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402

import mini_llamaindex as m  # noqa: E402

QUERY = "铜价上涨对线束成本的影响"


def build_real():
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答")
    docs = [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS]
    index = VectorStoreIndex.from_documents(docs, embed_model=Settings.embed_model)
    return index


def build_mini():
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答")
    docs = [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS]
    index = m.VectorStoreIndex.from_documents(docs, embed_model=m.Settings.embed_model)
    return index


def main() -> None:
    section("1. 真实侧：from_documents 后三库各写了什么")
    ridx = build_real()
    r_ds, r_vs, r_st = ridx.docstore, ridx.vector_store, ridx.storage_context
    r_docs = set(r_ds.docs.keys())
    r_emb = set(r_vs.data.embedding_dict.keys())
    r_nodes = set(ridx.index_struct.nodes_dict.keys())
    kv("docstore.docs 节点数", len(r_docs))
    kv("vector_store.embedding_dict 键数", len(r_emb))
    kv("index_struct.nodes_dict 键数", len(r_nodes))
    kv("三集合相等", r_docs == r_emb == r_nodes)
    kv("index_struct.index_id", ridx.index_struct.index_id)
    r_struct = r_st.index_store.index_structs()[0]
    kv("index_store 内 index_id 与之相同", ridx.index_struct.index_id == r_struct.index_id)
    target = next(n for n in r_ds.docs.values() if n.ref_doc_id == "d_alum")
    kv("embedding 维度", len(r_vs.data.embedding_dict[target.node_id]))
    kv("一个节点的 ref_doc_id", target.ref_doc_id)
    r_qe = ridx.as_query_engine(similarity_top_k=2)
    r_resp = r_qe.query(QUERY)
    kv("查询返回 source_nodes 数", len(r_resp.source_nodes))
    r_top = [(round(n.score, 4), n.node.ref_doc_id) for n in r_resp.source_nodes]
    kv("真实侧 top 结果", r_top)
    r_refs = sorted(n.ref_doc_id for n in r_ds.docs.values())

    section("2. mini 侧：同一语料、同一维度的三写")
    midx = build_mini()
    m_ds, m_vs, m_st = midx.docstore, midx.vector_store, midx.storage_context
    m_docs = set(m_ds.docs.keys())
    m_emb = set(m_vs.data["embedding_dict"].keys())
    m_nodes = set(midx.index_struct.nodes_dict.keys())
    kv("docstore.docs 节点数", len(m_docs))
    kv("vector_store.embedding_dict 键数", len(m_emb))
    kv("index_struct.nodes_dict 键数", len(m_nodes))
    kv("三集合相等", m_docs == m_emb == m_nodes)
    kv("index_struct.index_id", midx.index_struct.index_id)
    m_struct = m_st.index_store.index_structs()[0]
    kv("index_store 内 index_id 与之相同", midx.index_struct.index_id == m_struct.index_id)
    target_m = next(n for n in m_ds.docs.values() if n.ref_doc_id == "d_alum")
    kv("embedding 维度", len(m_vs.data["embedding_dict"][target_m.node_id]))
    kv("一个节点的 ref_doc_id", target_m.ref_doc_id)
    m_qe = midx.as_query_engine(similarity_top_k=2)
    m_resp = m_qe.query(QUERY)
    kv("查询返回 source_nodes 数", len(m_resp.source_nodes))
    m_top = [(round(n.score, 4), n.node.ref_doc_id) for n in m_resp.source_nodes]
    kv("mini 侧 top 结果", m_top)
    m_refs = sorted(n.ref_doc_id for n in m_ds.docs.values())

    section("3. 对照小结")
    kv("一致性 节点数 real=mini", len(r_docs) == len(m_docs))
    kv("一致性 ref_doc_id 集合一致", r_refs == m_refs)
    kv("一致性 top1 分数与出处", r_top[0] == m_top[0])
    kv("已知差异", "真实 docstore 经 get_all_ref_doc_info() 取 ref 映射、无 ref_doc_info 直属性；"
                 "IndexDict.nodes_dict 取值口径不同：真实存 node_id（data_structs.py:203），"
                 "mini 存 node.text（indices.py:190）")


if __name__ == "__main__":
    main()
