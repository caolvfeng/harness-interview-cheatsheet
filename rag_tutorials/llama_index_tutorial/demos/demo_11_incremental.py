#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_11_incremental.py —— 第 11 章 索引增量更新：insert / delete_ref_doc / 刷新

对应章节：第 11 章（RAG 组成 5 · 存储与持久化）
真实源码：
  llama_index/core/indices/base.py（BaseIndex.insert / insert_nodes / delete_ref_doc / refresh_ref_docs）
mini 模块：mini_llamaindex/indices.py（VectorStoreIndex.insert / insert_nodes / delete_ref_doc / refresh_ref_doc）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_11_incremental.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402

import mini_llamaindex as m  # noqa: E402

DOCS = COST_CORPUS[:3]


def real_docs():
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in DOCS]


def mini_docs():
    return [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in DOCS]


def counts(index):
    ds, vs, st = index.docstore, index.vector_store, index.index_struct
    d = vs.data
    emb = d.embedding_dict if hasattr(d, "embedding_dict") else d["embedding_dict"]
    return {
        "docstore": len(ds.docs),
        "vector_store": len(emb),
        "nodes_dict": len(st.nodes_dict),
    }


def has_ref(index, ref):
    refs = {n.ref_doc_id for n in index.docstore.docs.values()}
    d = index.vector_store.data
    emb_refs = set((d.text_id_to_ref_doc_id if hasattr(d, "text_id_to_ref_doc_id") else d["text_id_to_ref_doc_id"]).values())
    struct_refs = {index.docstore.docs[n].ref_doc_id for n in index.index_struct.nodes_dict.keys()}
    return ref in refs and ref in emb_refs and ref in struct_refs


def main() -> None:
    section("1. 真实侧：insert → delete_ref_doc → 刷新")
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答")
    ridx = VectorStoreIndex.from_documents(real_docs(), embed_model=Settings.embed_model)
    r0 = counts(ridx)
    kv("初始三库计数", r0)

    new_real = Document(doc_id="d_new", text="新增：物流仓储费用纳入 BOM 汇总。", metadata={"cat": "预测"})
    ridx.insert(new_real)
    r1 = counts(ridx)
    kv("insert 后三库计数", r1)
    kv("新文档三库均可定位", has_ref(ridx, "d_new"))

    ridx.delete_ref_doc("d_new", delete_from_docstore=True)
    r2 = counts(ridx)
    kv("delete 后三库计数", r2)
    kv("被删文档三库均不含", not has_ref(ridx, "d_new"))

    kv("真实侧是否存在 refresh_ref_doc", hasattr(ridx, "refresh_ref_doc"))
    updated = Document(doc_id="d_pred", text="更新后：物流仓储费用明细已纳入月度成本预测。", metadata={"cat": "预测"})
    try:
        res = ridx.refresh_ref_docs([updated])
        r_refreshed = any("仓储费用明细" in n.text for n in ridx.docstore.docs.values())
        kv("refresh_ref_docs 返回", res)
        kv("刷新后新文本已入库", r_refreshed)
    except Exception as e:  # noqa: BLE001
        kv("刷新异常", f"{type(e).__name__}: {str(e)[:120]}")

    section("2. mini 侧：insert → delete_ref_doc → refresh_ref_doc")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答")
    midx = m.VectorStoreIndex.from_documents(mini_docs(), embed_model=m.Settings.embed_model)
    m0 = counts(midx)
    kv("初始三库计数", m0)

    new_mini = m.Document(node_id="d_new", text="新增：物流仓储费用纳入 BOM 汇总。", metadata={"cat": "预测"})
    midx.insert(new_mini)
    m1 = counts(midx)
    kv("insert 后三库计数", m1)
    kv("新文档三库均可定位", has_ref(midx, "d_new"))

    midx.delete_ref_doc("d_new", delete_from_docstore=True)
    m2 = counts(midx)
    kv("delete 后三库计数", m2)
    kv("被删文档三库均不含", not has_ref(midx, "d_new"))

    kv("mini 是否存在 refresh_ref_doc", hasattr(midx, "refresh_ref_doc"))
    m_updated = m.Document(node_id="d_pred", text="更新后：物流仓储费用明细已纳入月度成本预测。", metadata={"cat": "预测"})
    midx.refresh_ref_doc(m_updated)
    m_refreshed = any("仓储费用明细" in n.text for n in midx.docstore.docs.values())
    kv("刷新后新文本已入库", m_refreshed)

    section("3. 对照小结")
    kv("一致性 insert 后三库计数 real=mini", r1 == m1)
    kv("一致性 delete 后三库计数 real=mini", r2 == m2)
    kv("一致性 刷新后新文本均入库", r_refreshed and m_refreshed)
    kv("已知差异", "真实侧无单数 refresh_ref_doc 方法，用已弃用的 refresh_ref_docs 返回 List[bool]；"
                 "mini 提供 refresh_ref_doc 单数方法；真实 delete_ref_doc 默认 delete_from_docstore=False（节点留 docstore），"
                 "mini 默认删除 docstore")


if __name__ == "__main__":
    main()
