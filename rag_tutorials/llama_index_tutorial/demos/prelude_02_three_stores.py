#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prelude_02_three_stores.py —— 第 0.3 节 索引不是一份数据：三库心智模型

对应章节：第 0.3 节（docstore / index_store / vector_store 各存什么、删除为何三库联动）
真实源码：llama-index-core/llama_index/core/storage/（docstore / index_store / vector_stores）
mini 模块：mini_llamaindex/stores.py（SimpleDocumentStore / SimpleIndexStore / SimpleVectorStore）
运行：.\\.venv\\Scripts\\python.exe demos\\prelude_02_three_stores.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_documents, DeterministicEmbedding, ScriptedLLM  # noqa: E402

import llama_index.core as lc  # noqa: E402
from llama_index.core.schema import Document as RealDocument  # noqa: E402
from llama_index.core.node_parser import SentenceSplitter as RealSplitter  # noqa: E402

from mini_llamaindex import (  # noqa: E402
    Document as MiniDocument,
    MockEmbedding,
    Settings as MiniSettings,
    SentenceSplitter as MiniSplitter,
    VectorStoreIndex as MiniIndex,
)


def _real_docs():
    return [
        RealDocument(text=x["text"], doc_id=x["id"], metadata={"cat": x["cat"]})
        for x in corpus_documents()
    ]


def _mini_docs():
    return [
        MiniDocument(text=x["text"], node_id=x["id"], metadata={"cat": x["cat"]})
        for x in corpus_documents()
    ]


def _real_snapshot(idx):
    ds = idx.docstore
    vs = idx.vector_store.data
    return {
        "docstore_docs": len(ds.docs),
        "ref_doc_info": len(ds.get_all_ref_doc_info()),
        "index_structs": len(idx.storage_context.index_store.index_structs()),
        "nodes_dict": len(idx.index_struct.nodes_dict),
        "embedding_dict": len(vs.embedding_dict),
        "text_id_to_ref": len(vs.text_id_to_ref_doc_id),
        "metadata_dict": len(vs.metadata_dict),
        "ref_ids": sorted(ds.get_all_ref_doc_info().keys()),
    }


def _mini_snapshot(idx):
    ds = idx.docstore
    vs = idx.vector_store.data
    return {
        "docstore_docs": len(ds.docs),
        "ref_doc_info": len(ds.ref_doc_info),
        "index_structs": len(idx.storage_context.index_store.index_structs()),
        "nodes_dict": len(idx.index_struct.nodes_dict),
        "embedding_dict": len(vs["embedding_dict"]),
        "text_id_to_ref": len(vs["text_id_to_ref_doc_id"]),
        "metadata_dict": len(vs["metadata_dict"]),
        "ref_ids": sorted(ds.ref_doc_info.keys()),
    }


def main() -> None:
    section("1. 建索引后：三库各存了什么（真实侧）")
    lc.Settings.llm = ScriptedLLM(lambda p: "离线答案：三库联动。")
    lc.Settings.embed_model = DeterministicEmbedding(16)
    real_idx = lc.VectorStoreIndex.from_documents(
        _real_docs(), transformations=[RealSplitter(chunk_size=64, chunk_overlap=8)]
    )
    real_before = _real_snapshot(real_idx)
    for k, v in real_before.items():
        kv(f"真实侧 {k}", v)

    section("2. 建索引后：三库各存了什么（mini 侧）")
    MiniSettings.llm = ScriptedLLM(lambda p: "离线答案：三库联动。")
    MiniSettings.embed_model = MockEmbedding(16)
    mini_idx = MiniIndex.from_documents(
        _mini_docs(), transformations=[MiniSplitter(chunk_size=64, chunk_overlap=8)]
    )
    mini_before = _mini_snapshot(mini_idx)
    for k, v in mini_before.items():
        kv(f"mini 侧 {k}", v)

    section("3. delete_ref_doc('d_harness') 前后三库联动")
    real_idx.delete_ref_doc("d_harness", delete_from_docstore=True)
    mini_idx.delete_ref_doc("d_harness", delete_from_docstore=True)
    real_after = _real_snapshot(real_idx)
    mini_after = _mini_snapshot(mini_idx)
    for label, snap in (("真实侧", real_after), ("mini 侧", mini_after)):
        kv(f"{label} 删除后 docstore_docs", snap["docstore_docs"])
        kv(f"{label} 删除后 ref_doc_info", snap["ref_doc_info"])
        kv(f"{label} 删除后 nodes_dict", snap["nodes_dict"])
        kv(f"{label} 删除后 embedding_dict", snap["embedding_dict"])
        kv(f"{label} 删除后 text_id_to_ref", snap["text_id_to_ref"])
        kv(f"{label} 删除后 metadata_dict", snap["metadata_dict"])
        kv(f"{label} 删除后剩余 ref_ids", snap["ref_ids"])

    section("4. 对照小结")
    same_before = all(real_before[k] == mini_before[k] for k in
                       ("docstore_docs", "ref_doc_info", "index_structs", "nodes_dict",
                        "embedding_dict", "text_id_to_ref", "metadata_dict"))
    same_after = all(real_after[k] == mini_after[k] for k in
                     ("docstore_docs", "ref_doc_info", "nodes_dict",
                      "embedding_dict", "text_id_to_ref", "metadata_dict"))
    same_ref = real_after["ref_ids"] == mini_after["ref_ids"]
    kv("断言1：删除前三库条目数两侧一致", same_before)
    kv("断言2：删除后三库条目数两侧一致", same_after)
    kv("断言3：删除后剩余 ref_doc_id 集合两侧一致", same_ref)
    kv(
        "已知差异",
        "真实 docstore 底层是 KVStore（文档哈希单独登记在 ref_doc 集合），mini 用进程内 dict；"
        "真实 vector_store.data 是 dataclass 属性访问，mini 是 dict 下标访问；三库的键集合与计数口径一致。",
    )


if __name__ == "__main__":
    main()
