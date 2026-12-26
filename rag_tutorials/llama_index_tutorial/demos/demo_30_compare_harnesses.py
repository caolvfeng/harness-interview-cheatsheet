#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_30_compare_harnesses.py —— 第 30 章 五套 RAG/Agent 框架机制对照（不联网、不引第三方框架）

对应章节：第 30 章（综合 · 与 Haystack / LangChain / RAGFlow / WeKnora 对照）
真实源码：llama_index/core/（workflow、query_engine/router_query_engine.py、response_synthesizers/factory.py）
mini 模块：mini_llamaindex/（workflow、query_engine、synthesize、agents、tools）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_30_compare_harnesses.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, ScriptedLLM  # noqa: E402

from llama_index.core import Settings  # noqa: E402
Settings.llm = ScriptedLLM(lambda _p: "x")
from llama_index.core.workflow import Workflow as RealWorkflow  # noqa: E402
import llama_index.core.query_engine as real_qe  # noqa: E402
from llama_index.core.response_synthesizers.factory import get_response_synthesizer  # noqa: E402
from llama_index.core.response_synthesizers.type import ResponseMode  # noqa: E402

import mini_llamaindex as m  # noqa: E402

# 内置常量对照表：组成 | LlamaIndex | Haystack | LangChain | RAGFlow | WeKnora
COMPARE: list[tuple[str, str, str, str, str, str]] = [
    ("1 数据基元 Schema",
     "Document/Node/NodeWithScore/QueryBundle 一等模型，扁平 metadata 贯穿全链",
     "Document dataclass（content/meta/embedding），组件间以 Document 流传递",
     "Document(page_content, metadata) 轻量结构，链输入输出多为 dict 或文档列表",
     "以 chunk 为核心记录（页码/标签/向量），字段由 DeepDoc 抽取",
     "文档/块/切片三级模型，切片绑定检索与评测元数据"),
    ("2 摄取与切分",
     "Readers + IngestionPipeline + SentenceSplitter 等 node_parser，变换链可组合",
     "DocumentLoaders + PreProcessor 清洗切分，Pipeline 节点串联",
     "DocumentLoader + TextSplitter，切分可挂 Runnable 链",
     "内置 DeepDoc 解析 + chunk 模板（表格/PDF/FAQ）",
     "文档解析与分块策略按知识库类型可配"),
    ("3 向量化 Embedding",
     "Embedding 接口 + Settings.embed_model，向量与检索解耦",
     "Embedder/EmbeddingRetriever 组件，嵌入模型可插拔",
     "Embeddings 抽象接口，VectorStore 持有嵌入模型",
     "对接多模型嵌入服务，入库批量向量化",
     "嵌入模型按知识库配置，向量可写入"),
    ("4 索引编制",
     "Vector/Summary/KeywordTable/DocumentSummary 多类 Index",
     "索引形态由检索器类型决定，DocumentStore 承载",
     "VectorStore 抽象（FAISS/Chroma…）+ 文档写入封装",
     "按知识库建向量集，chunk 与文档版本绑定",
     "知识库级索引，向量+关键词混合建索引"),
    ("5 存储与持久化",
     "docstore/index_store/vector_store 分层，可接外部向量库",
     "DocumentStore 持久化（SQLite/ES…），检索器直连",
     "VectorStore 实现 + 序列化，记忆与向量库分离",
     "文档库/块库/任务库落库，带版本与解析状态",
     "文档元数据与向量持久化，支持重建"),
    ("6 检索 Retrieval",
     "BaseRetriever + Vector/Summary/Keyword/Router/Fusion 检索器",
     "BM25/Embedding Retriever，Pipeline 内可多路汇合",
     "Retriever 抽象 + as_retriever()，可组合 MultiQuery/Ensemble",
     "混合检索（向量/关键词/重排），按模板召回块",
     "多路召回 + 重排，结果带相关性分"),
    ("7 查询变换",
     "QueryTransform/HyDE/SubQuestion/Router 变换",
     "QueryExpansion/Transformer 组件改写查询",
     "QueryTransformer Runnable，子问题分解可挂链",
     "查询侧模板与关键词扩展，模板驱动",
     "查询改写/召回策略可配"),
    ("8 后处理与重排",
     "BaseNodePostprocessor（Similarity/Keyword/Rerank/Metadata 替换）",
     "Ranker 组件（Transformer/LLM rerank）过滤排序",
     "reranker 包装为 Runnable，后处理函数挂链尾",
     "召回后重排模型精排，按相关度截断",
     "重排器过滤低分块"),
    ("9 回答合成",
     "Refine/CompactAndRefine/TreeSummarize/SimpleSummarize/Accumulate",
     "Generator 组件以检索上下文拼 prompt 生成答案",
     "chain/Runnable 拼 prompt → LLM，合成逻辑在链内",
     "模板化 prompt 生成，引用块回填",
     "上下文拼装 + LLM 生成，可带引用"),
    ("10 对话与记忆",
     "ChatMemoryBuffer + Context/Simple/Condense ChatEngine",
     "Memory 组件 + ChatGenerator，历史显式存取",
     "Memory 抽象 + LCEL 链，会话状态可外置",
     "会话/消息历史落库，多轮上下文可配",
     "会话记忆与检索上下文绑定"),
    ("11 工具与代理",
     "Tool/FunctionTool/QueryEngineTool + ReAct/FunctionAgent/AgentWorkflow",
     "Agent 组件 + Tools，Pipeline 内工具调用循环",
     "Tool + Agent/LCEL/LangGraph 编排，节点图驱动",
     "工作流编排问答，工具调用偏应用层",
     "检索代理与工具链可挂接"),
    ("12 工作流/可观测/评测",
     "Workflow 事件图 + instrumentation dispatcher + evaluation 评测器",
     "Pipeline DAG 编排 + tracing（OpenTelemetry），评测靠组件指标",
     "LangGraph 状态图 + callback/observability，Eval 独立套件",
     "任务流水线 + 日志审计，评测偏召回命中率",
     "检索评测闭环（命中/相关度），流程可观测"),
]

REAL_SYNTH_MODES = {
    "refine": "Refine",
    "compact": "CompactAndRefine",
    "tree_summarize": "TreeSummarize",
    "simple_summarize": "SimpleSummarize",
    "accumulate": "Accumulate",
}


def main() -> None:
    section("1. 五套系统按 12 组成对照（内置常量字典，未联网）")
    header = f"{'组成':<22}{'LlamaIndex':<34}{'Haystack':<30}{'LangChain':<30}{'RAGFlow':<28}{'WeKnora':<26}"
    print(header)
    for comp, li, hay, lc, rag, wk in COMPARE:
        print(f"{comp:<22}{li:<34}{hay:<30}{lc:<30}{rag:<28}{wk:<26}")

    section("2. 表里结论在真实源码中的三点证据")
    kv("断言1 Workflow.__module__", RealWorkflow.__module__)
    kv("断言1 实体位于独立 workflows 包", RealWorkflow.__module__ == "workflows.workflow")
    kv("断言2 RouterQueryEngine 可导入", hasattr(real_qe, "RouterQueryEngine"))

    detected = {}
    for mode, expect in REAL_SYNTH_MODES.items():
        synth = get_response_synthesizer(response_mode=ResponseMode(mode))
        detected[mode] = type(synth).__name__
    kv("断言3 五模式映射实测", detected)
    kv("断言3 映射与表内一致", detected == REAL_SYNTH_MODES)

    section("3. mini 侧对照导出与小结")
    kv("mini 侧导出 Workflow", hasattr(m, "Workflow"))
    kv("mini 侧导出 ReActAgent", hasattr(m, "ReActAgent"))
    kv("mini 侧导出 QueryEngineTool", hasattr(m, "QueryEngineTool"))
    kv("一致性 对照表共 12 组成", len(COMPARE) == 12)
    kv("一致性 两侧 Workflow 内核同名", RealWorkflow.__name__ == m.Workflow.__name__)
    kv("已知差异", "本表为机制定位对照，不评价优劣；真实 Workflow 实体在独立包 llama-index-workflows"
                 "（模块名 workflows.workflow），mini 实体在 mini_llamaindex.workflow；"
                 "外部框架列内容为公开机制概述，未联网核对其最新版本，选型时以各自官方文档为准")


if __name__ == "__main__":
    main()
