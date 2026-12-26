#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_07_settings.py —— 第 7 章 Settings 与全局依赖注入

对应章节：第 7 章（Settings 单例 / resolve_llm / resolve_embed_model / 显式传参覆盖全局）
真实源码：llama-index-core/llama_index/core/settings.py（_Settings 单例，惰性解析）
mini 模块：mini_llamaindex/settings.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_07_settings.py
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
    return [RealDocument(text=x["text"], doc_id=x["id"], metadata={"cat": x["cat"]}) for x in corpus_documents()]


def _mini_docs():
    return [MiniDocument(text=x["text"], node_id=x["id"], metadata={"cat": x["cat"]}) for x in corpus_documents()]


def main() -> None:
    section("1. 全局注入：Settings.llm / embed_model / node_parser 同一性")
    real_llm = ScriptedLLM(lambda p: "离线答案：Settings 演示。")
    real_emb = DeterministicEmbedding(16)
    real_sp = RealSplitter(chunk_size=64, chunk_overlap=8)
    lc.Settings.llm = real_llm
    lc.Settings.embed_model = real_emb
    lc.Settings.node_parser = real_sp
    kv("真实侧 Settings.llm is 注入对象", lc.Settings.llm is real_llm)
    kv("真实侧 Settings.embed_model is 注入对象", lc.Settings.embed_model is real_emb)
    kv("真实侧 Settings.node_parser is 注入对象", lc.Settings.node_parser is real_sp)

    mini_llm = ScriptedLLM(lambda p: "离线答案：Settings 演示。")
    mini_emb = MockEmbedding(16)
    mini_sp = MiniSplitter(chunk_size=64, chunk_overlap=8)
    MiniSettings.llm = mini_llm
    MiniSettings.embed_model = mini_emb
    MiniSettings.node_parser = mini_sp
    kv("mini 侧 Settings.llm is 注入对象", MiniSettings.llm is mini_llm)
    kv("mini 侧 Settings.embed_model is 注入对象", MiniSettings.embed_model is mini_emb)
    kv("mini 侧 Settings.node_parser is 注入对象", MiniSettings.node_parser is mini_sp)
    same_llm = lc.Settings.llm is real_llm and MiniSettings.llm is mini_llm
    same_emb_id = lc.Settings.embed_model is real_emb and MiniSettings.embed_model is mini_emb

    section("2. 显式传参覆盖全局 embed_model（维度 8 胜出）")
    real_idx = lc.VectorStoreIndex.from_documents(_real_docs(), embed_model=DeterministicEmbedding(8))
    real_dim = len(next(iter(real_idx.vector_store.data.embedding_dict.values())))
    kv("真实侧 显式 embed_model 向量维度", real_dim)
    mini_idx = MiniIndex.from_documents(_mini_docs(), embed_model=MockEmbedding(8))
    mini_dim = len(next(iter(mini_idx.vector_store.data["embedding_dict"].values())))
    kv("mini 侧 显式 embed_model 向量维度", mini_dim)

    section("3. 未配置模型时的解析行为（不联网、不调用 API）")
    lc.Settings._llm = None
    lc.Settings._embed_model = None
    try:
        _ = lc.Settings.llm
        kv("真实侧 未设 llm 读取结果", "无异常")
    except Exception as e:
        kv("真实侧 未设 llm 读取异常类型", type(e).__name__)
    MiniSettings.reset()
    try:
        MiniSettings.resolve_llm()
        kv("mini 侧 未设 llm 读取结果", "无异常")
    except Exception as e:
        kv("mini 侧 未设 llm 读取异常类型", type(e).__name__)
    try:
        MiniSettings.resolve_embed_model()
        kv("mini 侧 未设 embed 读取结果", "无异常")
    except Exception as e:
        kv("mini 侧 未设 embed 读取异常类型", type(e).__name__)

    section("4. 对照小结")
    same_dim = real_dim == mini_dim == 8
    kv("断言1：两侧 Settings.llm 都返回同一注入对象", same_llm)
    kv("断言2：两侧 Settings.embed_model 都返回同一注入对象", same_emb_id)
    kv("断言3：显式传参覆盖后两侧向量维度都为 8", same_dim)
    kv(
        "已知差异",
        "真实 Settings 是 dataclass，llm/embed_model 在 property getter 内惰性 resolve_llm/resolve_embed_model，"
        "未配置时落到 OpenAI（本机未装 llama-index-llms-openai，读取抛 ImportError）；mini 不内置模型，"
        "resolve_llm/resolve_embed_model 未配置直接抛 ValueError。真实无公开 resolve_llm() 方法，"
        "同一性用 `Settings.llm is 对象` 判断；mini 提供 resolve_llm()/resolve_embed_model() 方法。",
    )


if __name__ == "__main__":
    main()
