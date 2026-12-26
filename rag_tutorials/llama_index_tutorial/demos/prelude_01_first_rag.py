#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prelude_01_first_rag.py —— 第 0.2 节 LlamaIndex 最小骨架：五行代码背后发生了什么

对应章节：第 0.2 节（最小 RAG：真实侧 / mini 侧并排）
真实源码：llama-index-core/llama_index/core/indices/vector_store/base.py（VectorStoreIndex）
mini 模块：mini_llamaindex/indices.py（VectorStoreIndex）
运行：.\\.venv\\Scripts\\python.exe demos\\prelude_01_first_rag.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_documents, DeterministicEmbedding, ScriptedLLM  # noqa: E402

# ── 真实侧 ──
import llama_index.core as lc  # noqa: E402
from llama_index.core.schema import Document as RealDocument  # noqa: E402
from llama_index.core.node_parser import SentenceSplitter as RealSplitter  # noqa: E402

# ── mini 侧 ──
from mini_llamaindex import (  # noqa: E402
    Document as MiniDocument,
    MockEmbedding,
    Settings as MiniSettings,
    SentenceSplitter as MiniSplitter,
    VectorStoreIndex as MiniIndex,
)

QUERY = "铜价上涨对线束成本的影响"
ANSWER = "离线答案：铜价上行会推高低压线束单价，需按季度跟踪铜价。"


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


def main() -> None:
    section("1. 真实侧（llama-index-core 0.14.27，离线脚本化模型）")
    real_settings = lc.Settings
    real_settings.llm = ScriptedLLM(lambda p: ANSWER)
    real_settings.embed_model = DeterministicEmbedding(16)
    real_idx = lc.VectorStoreIndex.from_documents(
        _real_docs(), transformations=[RealSplitter(chunk_size=64, chunk_overlap=8)]
    )
    real_engine = real_idx.as_query_engine(similarity_top_k=2)
    real_resp = real_engine.query(QUERY)
    real_top = [(n.node.ref_doc_id, round(n.score, 4)) for n in real_resp.source_nodes]
    kv("回答文本", real_resp.response)
    kv("top 节点 (ref_doc_id, score)", real_top)
    kv("docstore.docs 节点数", len(real_idx.docstore.docs))
    kv("index_struct.nodes_dict 条数", len(real_idx.index_struct.nodes_dict))

    section("2. mini 侧（mini_llamaindex，同一语料 / 同一参数 / 同一 handler）")
    MiniSettings.llm = ScriptedLLM(lambda p: ANSWER)
    MiniSettings.embed_model = MockEmbedding(16)
    mini_idx = MiniIndex.from_documents(
        _mini_docs(), transformations=[MiniSplitter(chunk_size=64, chunk_overlap=8)]
    )
    mini_engine = mini_idx.as_query_engine(similarity_top_k=2)
    mini_resp = mini_engine.query(QUERY)
    mini_top = [(n.node.ref_doc_id, round(n.score, 4)) for n in mini_resp.source_nodes]
    kv("回答文本", mini_resp.response)
    kv("top 节点 (ref_doc_id, score)", mini_top)
    kv("docstore.docs 节点数", len(mini_idx.docstore.docs))
    kv("index_struct.nodes_dict 条数", len(mini_idx.index_struct.nodes_dict))

    section("3. 对照小结")
    same_top1 = real_top[0] == mini_top[0]
    same_top2 = real_top[1] == mini_top[1]
    same_docs = len(real_idx.docstore.docs) == len(mini_idx.docstore.docs)
    same_nodes = len(real_idx.index_struct.nodes_dict) == len(mini_idx.index_struct.nodes_dict)
    same_answer = real_resp.response == mini_resp.response
    kv("断言1：top1 (ref_doc_id, score) 两侧一致", same_top1)
    kv("断言2：top2 (ref_doc_id, score) 两侧一致", same_top2)
    kv("断言3：docstore 节点数两侧一致", same_docs)
    kv("断言4：index_struct.nodes_dict 条数两侧一致", same_nodes)
    kv("断言5：回答文本两侧一致", same_answer)
    kv(
        "已知差异",
        "两侧 prompt 包装文本逐字不同（真实走 messages_to_prompt，mini 按 role 拼行）；"
        "node_id 真实侧为文档显式 doc_id，mini 侧复用 node_id，节点内部哈希口径也不同，故不比较 id 与 hash。",
    )


if __name__ == "__main__":
    main()
