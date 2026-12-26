# -*- coding: utf-8 -*-
"""第 27 章 横向对比 —— LightRAG vs Microsoft GraphRAG / RAGFlow GraphRAG / LlamaIndex PropertyGraph。

演示机制
--------
按固定维度（图构建方式、是否社区报告、检索模式、默认后端、评测内置程度、第三方对比
标注口径）输出静态对照表。LightRAG 侧事实带来真实源码锚点；第三方产品侧本教程
未联网核验，统一标注「本教程未联网核验」，不写版本号、不写 benchmark 数字。

诚实口径（必须先读）
--------------------
- 仓库内未出现 RAGFlow GraphRAG、LlamaIndex PropertyGraph 的版本号 / 参数 / 评测数字；
- LlamaIndex 在 LightRAG 仓库内仅作为 LLM/embedding 接入集成出现
  （``lightrag/llm/llama_index_impl.py``；docs/ProgramingWithCore.md L592-594），
  不是 PropertyGraph 对照产品；
- 第三方能力描述一律以「未联网核验」为准，讲义正文再做定性差异表达。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 定位自述：``README.md`` L293（lightweight KG RAG，Microsoft GraphRAG 高效替代）；
- 无社区报告：``README.md`` L299（does not rely on inefficient community reports）；
- 评测脚本：``lightrag/evaluation/``（eval_rag_quality / offline_retrieval_check / compare_eval_runs）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import section, kv  # noqa: E402

UNVERIFIED = "本教程未联网核验"

ROWS = [
    {
        "dimension": "图构建方式",
        "lightrag": "LLM 抽取实体/关系 JSON，跨文档归并建图；无社区聚类，标签为实体类型/节点名",
        "microsoft_graphrag": UNVERIFIED,
        "ragflow_graphrag": UNVERIFIED,
        "llamaindex_propertygraph": UNVERIFIED,
    },
    {
        "dimension": "是否社区报告",
        "lightrag": "无社区报告；不走超边/社区摘要路线（README.md L299）",
        "microsoft_graphrag": UNVERIFIED,
        "ragflow_graphrag": UNVERIFIED,
        "llamaindex_propertygraph": UNVERIFIED,
    },
    {
        "dimension": "检索模式",
        "lightrag": "naive / local / global / hybrid / mix（另有 bypass 旁路），默认 mix",
        "microsoft_graphrag": UNVERIFIED,
        "ragflow_graphrag": UNVERIFIED,
        "llamaindex_propertygraph": UNVERIFIED,
    },
    {
        "dimension": "默认后端",
        "lightrag": "JsonKVStorage + NanoVectorDBStorage + NetworkXStorage + JsonDocStatusStorage（本地零依赖基线）",
        "microsoft_graphrag": UNVERIFIED,
        "ragflow_graphrag": UNVERIFIED,
        "llamaindex_propertygraph": UNVERIFIED,
    },
    {
        "dimension": "评测内置程度",
        "lightrag": "RAGAS 答案质量 + 离线 oracle 召回 + 配对 run 对比；无图构建抽取 precision/recall/重复率指标",
        "microsoft_graphrag": UNVERIFIED,
        "ragflow_graphrag": UNVERIFIED,
        "llamaindex_propertygraph": UNVERIFIED,
    },
    {
        "dimension": "第三方对比标注口径",
        "lightrag": "仓库内无 RAGFlow / LlamaIndex PropertyGraph 版本号或 benchmark；LlamaIndex 仅作 LLM/embedding 集成",
        "microsoft_graphrag": "仓库自述为高效替代（README.md L293），未引用第三方评测数字",
        "ragflow_graphrag": UNVERIFIED,
        "llamaindex_propertygraph": UNVERIFIED,
    },
]


def main() -> None:
    print(section("27.1 静态对照表（LightRAG 侧带锚点，第三方未联网核验）"))
    for row in ROWS:
        print(kv("row", row))

    print(section("27.2 对比纪律声明"))
    print(kv("unverified_products", ["Microsoft GraphRAG", "RAGFlow GraphRAG", "LlamaIndex PropertyGraph"]))
    print(kv("lightrag_dimension_count", len(ROWS)))
    print(kv("no_version_numbers", "第三方侧不写版本号、参数表与 benchmark 数字"))
    print(kv("no_benchmark", "仓库自述评测指向 docs/Reproduce.md；本教程不补仓库外数字"))
    print(kv("llamaindex_note", "LightRAG 仓库内 LlamaIndex 仅为 LLM/embedding 接入集成，不是 PropertyGraph 对照产品"))
    print(kv("dimension_anchors", {
        "图构建方式": "lightrag/operate.py 抽取与归并阶段",
        "是否社区报告": "README.md L299；仓库无 Leiden/社区聚类",
        "检索模式": "lightrag/base.py L96-104；lightrag/operate.py 五模式路径",
        "默认后端": "lightrag/lightrag.py L890-899",
        "评测内置程度": "lightrag/evaluation/ 三脚本",
        "第三方对比标注口径": "README.md L293；docs/ProgramingWithCore.md L592-594",
    }))
    print(kv("sources", [
        "lightrag/kg/__init__.py",
        "lightrag/lightrag.py",
        "lightrag/evaluation/eval_rag_quality.py",
        "README.md",
        "docs/ProgramingWithCore.md",
    ]))
    print(kv("self_positioning", "lightweight knowledge-graph RAG framework，efficient alternative to Microsoft GraphRAG（README.md L293）"))
    print(kv("third_party_scope", "RAGFlow GraphRAG / LlamaIndex PropertyGraph 能力与版本本教程未联网核验，不在对照表中定性"))
    print(kv("review_pointer", "第 28 章只复用模式覆盖、成本取舍与故障排查表达，不输出第三方优劣结论"))

    print(section("27.3 第 28 章复用指针"))
    print(kv("reuse_demo_25", "demo_25_capstone_five_modes：五模式答案/来源/成本对照，供求职讲“模式覆盖与成本取舍”"))
    print(kv("reuse_demo_26", "demo_26_failure_review：四类故障现象→根因→修法，供面试讲“图 RAG 常见失败与排查”"))
    print(kv("reuse_demo_27", "demo_27_compare_products：横向维度与未核验口径，供避免把未核验信息写进对比结论"))


if __name__ == "__main__":
    main()
