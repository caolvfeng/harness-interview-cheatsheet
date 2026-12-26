# -*- coding: utf-8 -*-
"""第 29 章 横向对比 —— mini_ragflow 与手写管道 / LlamaIndex / Haystack / LightRAG / WeKnora 静态对照表，及能力边界清单。

真实锚点：internal/agent、internal/rag、internal/engine、internal/agentic_rag 等；commit 229eb4dc。
口径：mini 列为本教程内核事实；产品列仅写公开资料可核实部分，未核实处标注 NA，以已交付同类教程为准。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

NA = "未核实（以已交付同类教程为准）"

# 维度：解析/分块/索引/检索融合/重排/GraphRAG/工作流/Agent/MCP/评测/多租户/语言
COMPARE_ROWS = [
    {"dimension": "解析（版面/表格/OCR）", "mini_ragflow": "规则版面分类 + 表格归并 + OCR 字形映射", "handcraft": "依赖现成 PDF 抽取库自行拼装", "llamaindex": "文档加载器/转换器集成", "haystack": "Document Converter 组件", "lightrag": "文本接入，可配合 MinerU", "weknora": "Python docreader gRPC 解析微服务"},
    {"dimension": "分块模板", "mini_ragflow": "naive/qa/table/laws/manual/book/paper/one 共 8 种", "handcraft": "固定窗口或正则", "llamaindex": "多种 NodeParser", "haystack": "Splitter 组件", "lightrag": "内置分块", "weknora": "Go 主服务内切块"},
    {"dimension": "索引（向量+全文）", "mini_ragflow": "内存倒排 + 64 维哈希向量", "handcraft": "自行接入向量库与倒排", "llamaindex": "向量/列表/树/关键词索引", "haystack": "文档存储 + 向量库集成", "lightrag": "向量 + 知识图谱双层", "weknora": "pgvector + BM25，可选 ES/Milvus 等"},
    {"dimension": "检索融合", "mini_ragflow": "向量+关键词 hybrid 加权归一；另附 RRF", "handcraft": "手写分数拼接", "llamaindex": "检索器组合与查询融合", "haystack": "多路检索器经 Pipeline 连接", "lightrag": "低层实体 + 高层主题双层混合", "weknora": "多路检索融合"},
    {"dimension": "重排", "mini_ragflow": "启发式：词覆盖度 + 短语 bonus + 原分 ×0.2", "handcraft": "通常无", "llamaindex": "rerank 模型集成", "haystack": "Ranker 组件", "lightrag": NA, "weknora": NA},
    {"dimension": "GraphRAG", "mini_ragflow": "规则实体关系图 GraphIndex + local/global", "handcraft": "通常无", "llamaindex": "Property/Knowledge Graph 索引", "haystack": "非内置核心", "lightrag": "知识图谱为核心特色双层架构", "weknora": "可选 Neo4j 实体关系存储"},
    {"dimension": "工作流编排", "mini_ragflow": "Canvas DSL：begin/retrieval/llm/condition/end", "handcraft": "脚本顺序执行", "llamaindex": "Workflows 事件驱动", "haystack": "Pipeline DAG 编排", "lightrag": NA, "weknora": NA},
    {"dimension": "Agent 工具循环", "mini_ragflow": "AgenticRAG 规划循环 + ToolRegistry + scope", "handcraft": "通常无", "llamaindex": "ReAct/function-calling Agent", "haystack": "Haystack Agent 与工具组件", "lightrag": NA, "weknora": "含 Agent 推理链路（以官方教程为准）"},
    {"dimension": "MCP", "mini_ragflow": "仅注册表概念，未接真实 MCP 协议", "handcraft": "无", "llamaindex": "MCP 工具集成", "haystack": "MCP 连接器", "lightrag": NA, "weknora": NA},
    {"dimension": "评测", "mini_ragflow": "hit@k/recall/MRR/faithfulness/citation/refusal", "handcraft": "手写脚本统计", "llamaindex": "评测回调与数据集", "haystack": "evaluation 组件", "lightrag": NA, "weknora": NA},
    {"dimension": "多租户", "mini_ragflow": "MemoryDB 租户隔离，越权抛 PermissionDeniedError", "handcraft": "通常无", "llamaindex": "框架层不内置产品级多租户", "haystack": "平台层不内置多租户", "lightrag": NA, "weknora": NA},
    {"dimension": "实现语言", "mini_ragflow": "Python 3.12，标准库零依赖", "handcraft": "按实现", "llamaindex": "Python（TS 生态另有配套）", "haystack": "Python", "lightrag": "Python", "weknora": "Go + Vue 3 + Python(docreader)"},
]

HAVE_LIST = [
    "领域对象与状态机：Knowledgebase/Document/Task/Chunk/Conversation",
    "内存任务队列：租约、心跳、失败重试、过期回收",
    "规则解析：版面分类、表格归并、OCR 字形映射",
    "8 种分块模板与 metadata/title_path 沉淀",
    "内存倒排 + 哈希向量索引，向量/关键词/混合检索",
    "RRF/加权融合与启发式 rerank、阈值过滤",
    "规则实体关系图与 local/global 检索、RAPTOR 摘要树",
    "Canvas DSL 工作流与 AgenticRAG 工具循环",
    "离线评测指标族、多租户越权隔离与安全四道关",
]

LACK_LIST = [
    "真实大模型/embedding/rerank 调用（ScriptedModel 为占位）",
    "真实持久化：MySQL/Redis/对象存储与分布式部署",
    "真实 MCP 协议服务端与客户端、外部向量数据库后端",
    "社区聚类式 GraphRAG、多模态解析、生产级 SSE 流式链路",
    "API key 鉴权网关、审计日志、水平扩缩容与资源配额",
]


def demo_table() -> None:
    print(S.section("29.1 横向对照表（未核实项已标注 NA）"))
    for row in COMPARE_ROWS:
        print(S.kv("row", row))


def demo_boundaries() -> None:
    print(S.section("29.2 mini_ragflow 能力边界：有什么 / 没有什么"))
    print(S.kv("have", HAVE_LIST))
    print(S.kv("lack", LACK_LIST))


def main() -> None:
    demo_table()
    demo_boundaries()


if __name__ == "__main__":
    main()
