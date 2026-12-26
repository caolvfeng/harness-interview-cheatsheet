#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_01_twelve_components.py —— 第 1 章 全景：LlamaIndex 的定位、12 组成与两条轨道

对应章节：第 1 章（12 组成清单与章节映射）
真实源码：llama-index-core/llama_index/core/（480 个 .py，按 RAG 12 组成划分）
mini 模块：mini_llamaindex/（21 个模块，按同一 12 组成划分）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_01_twelve_components.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_documents, DeterministicEmbedding, ScriptedLLM  # noqa: E402

import llama_index.core as lc  # noqa: E402
from llama_index.core.schema import Document as RealDocument, TextNode as RealTextNode  # noqa: E402
from llama_index.core.node_parser import SentenceSplitter as RealSplitter  # noqa: E402
from llama_index.core.workflow import Workflow as RealWorkflow  # noqa: E402
from llama_index.core.agent.workflow import FunctionAgent as RealFA, ReActAgent as RealRA  # noqa: E402

from mini_llamaindex import (  # noqa: E402
    Document as MiniDocument,
    MockEmbedding,
    Settings as MiniSettings,
    SentenceSplitter as MiniSplitter,
    VectorStoreIndex as MiniIndex,
    ScriptedLLM as MiniLLM,
    Workflow as MiniWorkflow,
    FunctionAgent as MiniFA,
    ReActAgent as MiniRA,
)

# 12 组成表：编号 / 中文名 / 真实源码主文件 / mini 模块 / 涵盖章
COMPONENTS = [
    ("1", "数据基元 Schema", "schema.py", "schema / prompts", "2-3"),
    ("2", "摄取与切分 Ingestion", "readers/、node_parser/、ingestion/", "readers / splitters / ingestion", "4-5"),
    ("3", "向量化 Embedding", "embeddings/、settings.py", "embeddings / settings", "6-7"),
    ("4", "索引编制 Indexing", "indices/", "indices", "8-9"),
    ("5", "存储与持久化 Storage", "storage/、vector_stores/", "stores", "10-11"),
    ("6", "检索 Retrieval", "base/base_retriever.py、indices/vector_store/", "retrievers", "12"),
    ("7", "查询变换 Query Transformation", "indices/query/query_transform/", "query", "13-14"),
    ("8", "后处理与重排 Postprocessing", "postprocessor/", "postprocessors", "15-16"),
    ("9", "回答合成 Synthesis", "response_synthesizers/、prompts/", "synthesize", "18-20"),
    ("10", "对话与记忆 Chat & Memory", "memory/、chat_engine/", "memory / chat_engine", "21-22"),
    ("11", "工具与代理 Tools & Agents", "tools/、agent/", "tools / agents", "23-25、27"),
    ("12", "工作流/可观测/评测", "workflow/、instrumentation/、evaluation/", "workflow / observability / evaluation", "26、28"),
]


def main() -> None:
    section("1. RAG 十二组成对照表")
    print(f"{'编号':<4}{'中文名':<28}{'真实源码主文件':<36}{'mini 模块':<34}{'章'}")
    for cid, name, real_src, mini_mod, chap in COMPONENTS:
        print(f"{cid:<4}{name:<28}{real_src:<36}{mini_mod:<34}{chap}")

    section("2. 真实侧实际 import 路径与版本探测")
    kv("llama_index.core.__version__", lc.__version__)
    kv("TextNode 在 core.__all__ 中", "TextNode" in lc.__all__)
    kv("core.__all__ 名字数", len(lc.__all__))
    kv("Workflow.__module__", RealWorkflow.__module__)
    kv("FunctionAgent.__module__", RealFA.__module__)
    kv("ReActAgent.__module__", RealRA.__module__)
    kv("TextNode 真实导入路径", "llama_index.core.schema")

    section("3. 一次查询触发的 LLM 调用次数（两侧并排）")
    real_llm = ScriptedLLM(lambda p: "离线答案：线束成本随铜价波动。")
    lc.Settings.llm = real_llm
    lc.Settings.embed_model = DeterministicEmbedding(16)
    real_docs = [RealDocument(text=x["text"], doc_id=x["id"], metadata={"cat": x["cat"]}) for x in corpus_documents()]
    real_idx = lc.VectorStoreIndex.from_documents(real_docs, transformations=[RealSplitter(chunk_size=64, chunk_overlap=8)])
    real_idx.as_query_engine(similarity_top_k=2).query("铜价上涨对线束成本的影响")
    kv("真实侧 LLM 调用次数 (len(llm.calls))", len(real_llm.calls))

    mini_llm = MiniLLM(lambda p: "离线答案：线束成本随铜价波动。")
    MiniSettings.llm = mini_llm
    MiniSettings.embed_model = MockEmbedding(16)
    mini_docs = [MiniDocument(text=x["text"], node_id=x["id"], metadata={"cat": x["cat"]}) for x in corpus_documents()]
    mini_idx = MiniIndex.from_documents(mini_docs, transformations=[MiniSplitter(chunk_size=64, chunk_overlap=8)])
    mini_idx.as_query_engine(similarity_top_k=2).query("铜价上涨对线束成本的影响")
    kv("mini 侧 LLM 调用次数 (len(llm.calls))", len(mini_llm.calls))
    kv("mini Workflow.__module__", MiniWorkflow.__module__)
    kv("mini FunctionAgent.__module__", MiniFA.__module__)
    kv("mini ReActAgent.__module__", MiniRA.__module__)

    section("4. 对照小结")
    same_llm_calls = len(real_llm.calls) == len(mini_llm.calls)
    kv("断言1：一次查询两侧 LLM 调用次数一致", same_llm_calls)
    kv("断言2：TextNode 都不在顶层 __all__（真实侧）/ 由 mini 顶层导出", "TextNode" not in lc.__all__)
    kv(
        "已知差异",
        "真实 Workflow 实体在独立包 llama-index-workflows（模块名 workflows.workflow），"
        "mini 实体在 mini_llamaindex.workflow；真实侧 FunctionAgent/ReActAgent 在 agent/workflow/ 子包，"
        "mini 侧合并在 agents.py。模块命名口径不同，但 12 组成划分一一对应。",
    )


if __name__ == "__main__":
    main()
