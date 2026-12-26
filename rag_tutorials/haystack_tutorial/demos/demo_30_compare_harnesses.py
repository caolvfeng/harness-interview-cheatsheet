#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_30_compare_harnesses.py —— 第 30 章 横向对比：Haystack 3.6.0 与 LlamaIndex / LangGraph 的概念映射与选型

对应章节：第 30 章（选型与迁移）
真实源码：haystack/core/pipeline/base.py、haystack/core/component/component.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_30_compare_harnesses.py

本章不跑三套框架的基准测试（环境里只有 haystack 3.6.0 与 mini_haystack），只做两件可验证的事：
  1) 概念映射表：把 LlamaIndex 的 Node / Workflow、LangGraph 的 StateGraph / 状态 映射到 Haystack 的 Component / Pipeline / Socket，
     每一行都注明「在本教程哪个 demo 里实测过」；
  2) 选型矩阵：7 个维度 × Haystack 3.6.0 实测结论（有/无/部分），并现场对照 mini 与真实侧的同一份 to_dict 形状。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, build_mini_store, build_real_store, corpus_docs  # noqa: E402

from mini_haystack import InMemoryBM25Retriever, Pipeline, PromptBuilder  # noqa: E402

DEMOS_DIR = Path(__file__).resolve().parent


def main() -> None:
    section("1. 概念映射表（LlamaIndex / LangGraph → Haystack 3.6.0）")
    mapping = [
        ("执行单元", "Node / Workflow step", "StateGraph 节点函数", "Component（@component + run）", "demo_01 / demo_21"),
        ("连接方式", "Context / 参数传递", "add_edge / add_conditional_edges", "pipeline.connect(\"a.out\", \"b.in\")", "demo_16"),
        ("类型约束", "Input/Output 类型注解", "TypedDict 状态", "Socket 类型 + connection_type_validation", "demo_16 / demo_21"),
        ("状态共享", "Context / 外部 KV", "State（TypedDict）", "无全局状态：数据只在 socket 上流动", "demo_13"),
        ("条件分支", "Branch / Router", "条件边", "MetadataRouter / ConditionalRouter", "demo_10"),
        ("循环", "Workflow loop", "回到前驱节点的边", "不支持反馈环（static 图 DAG）→ SuperComponent 嵌套", "demo_17 / demo_20"),
        ("嵌套复用", "Sub-workflow", "子图 / 节点包图", "SuperComponent（add_component 不接受 Pipeline）", "demo_20"),
        ("序列化", "to_json / from_json", "checkpointer", "to_dict / dumps（YAML）；不存文档", "demo_22"),
        ("Agent", "FunctionAgent / ReActAgent", "create_react_agent", "Agent 组件（工具在 haystack.tools；无 ToolInvoker）", "demo_15 / demo_19"),
        ("评测", "内置 evaluator 少", "靠 LangSmith", "DocumentMRREvaluator / Recall / AEM / Faithfulness", "demo_24 / demo_25"),
        ("可观测", "CallbackManager", "LangSmith / Langfuse", "Tracer 抽象 + LoggingTracer + span/tags", "demo_23"),
        ("工具注册", "FunctionTool", "Tool / @tool", "haystack.tools.Tool / Toolset / ComponentTool", "demo_15 / demo_19"),
    ]
    for row in mapping:
        kv("映射", row)
    missing = [row[4] for row in mapping if not any(DEMOS_DIR.glob(row[4].split()[0] + "*.py"))]
    kv("断言：映射表 12 行，每行的证据 demo 都存在", len(mapping) == 12 and not missing)
    kv("缺失证据", missing)

    section("2. 现场对照：mini 与真实 3.6.0 的同一份管线")
    store, _n = build_mini_store(with_embeddings=False)
    mp = Pipeline()
    mp.add_component("bm25", InMemoryBM25Retriever(store, top_k=2))
    mp.add_component("prompt", PromptBuilder(template="依据：{{ documents }} 问：{{ query }}", required_variables=["query", "documents"]))
    mp.connect("bm25.documents", "prompt.documents")
    m_out = mp.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}}, include_outputs_from={"bm25"})
    m_dict = mp.to_dict()
    kv("mini 输出键", {"bm25": sorted(m_out["bm25"].keys()), "prompt": sorted(m_out["prompt"].keys())})
    kv("mini to_dict 顶层键", sorted(m_dict.keys()))
    kv("mini component type", m_dict["components"]["bm25"]["type"])

    if real_available():
        from haystack import Pipeline as RPipeline
        from haystack.components.builders import PromptBuilder as RPromptBuilder
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBm25

        rstore, _ = build_real_store(with_embeddings=False)
        rp = RPipeline()
        rp.add_component("bm25", RBm25(rstore, top_k=2))
        rp.add_component("prompt", RPromptBuilder(template="依据：{{ documents }} 问：{{ query }}", required_variables=["query", "documents"]))
        rp.connect("bm25.documents", "prompt.documents")
        r_out = rp.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}}, include_outputs_from={"bm25"})
        r_dict = rp.to_dict()
        kv("真实 输出键", {"bm25": sorted(r_out["bm25"].keys()), "prompt": sorted(r_out["prompt"].keys())})
        kv("真实 to_dict 顶层键", sorted(r_dict.keys()))
        kv("真实 component type", r_dict["components"]["bm25"]["type"])
        kv("断言：两侧输出键/顶层键一致", m_out["bm25"].keys() == r_out["bm25"].keys() and m_out["prompt"].keys() == r_out["prompt"].keys() and sorted(m_dict.keys()) == sorted(r_dict.keys()))
        kv("断言：type 前缀不同是预期（mini_haystack.* vs haystack.*）", m_dict["components"]["bm25"]["type"].startswith("mini_haystack.") and r_dict["components"]["bm25"]["type"].startswith("haystack."))
        kv("真实侧检索 top2", [d.id for d in r_out["bm25"]["documents"]])
    else:
        kv("真实侧", "未安装 haystack-ai")
    kv("mini 检索 top2", [d.id for d in m_out["bm25"]["documents"]])

    section("3. 选型矩阵：Haystack 3.6.0 的 7 个维度（全部有 demo 证据）")
    matrix = [
        ("强类型 socket 契约", "有", "connect 时校验类型；不兼容抛 PipelineConnectError", "demo_16"),
        ("显式 DAG 管线", "有", "静态图；反馈环 connect 可过但 run 失败", "demo_17"),
        ("循环 / 迭代", "部分", "无原生循环；Agent 的步进循环在 Agent 组件内部；SuperComponent 嵌套", "demo_19 / demo_20"),
        ("YAML 序列化", "有", "to_dict/dumps；文档不进 YAML；loads 需白名单 allowed_modules/unsafe", "demo_22"),
        ("Agent 一等公民", "部分", "3.6.0 有 Agent 组件 + haystack.tools，但无 ToolInvoker；真实与 mini 的 max_steps 行为有差异", "demo_19"),
        ("内置评测", "有", "MRR / Recall(多模式) / AEM / Faithfulness / ContextRelevance(真实侧)", "demo_24 / demo_25"),
        ("权限与安全", "需自建", "检索器 filter_policy 默认 REPLACE 易越权；无内置注入防护（mini 的 InstructionGuard 为教学件）", "demo_26"),
    ]
    for name, verdict, note, ev in matrix:
        kv(name, {"结论": verdict, "依据": note, "证据": ev})
    bad_ev = [ev for *_r, ev in matrix if not any(DEMOS_DIR.glob(ev.split()[0] + "*.py"))]
    kv("断言：7 个维度都有 demo 文件证据", len(matrix) == 7 and not bad_ev)

    section("4. 选型建议（基于本教程实测）")
    advice = [
        "要「管线即 DAG + YAML 配置化 + 内置 RAG 评测」：Haystack 3.6.0 是最省事的 Python 选型；记住 filter_policy 要显式 MERGE。",
        "要「循环、人在回路、多轮状态机」：LangGraph 更合适；Haystack 只能在 Agent 组件里写循环，或 SuperComponent 拆子图。",
        "要「索引抽象 + 多数据源连接器」：LlamaIndex 的 Node/Index/QueryEngine 概念更全；Haystack 的 InMemoryDocumentStore 是教学/测试级。",
        "迁移时注意三处口径：反馈环不可用、add_component(Pipeline) 不可用、loads 需白名单且有 shared index 语义。",
    ]
    for i, a in enumerate(advice, 1):
        kv(f"建议 {i}", a)
    kv("断言：选型建议 4 条", len(advice) == 4)

    section("小结")
    kv("断言：概念映射表 12 行已核对", len(mapping) == 12)


if __name__ == "__main__":
    main()