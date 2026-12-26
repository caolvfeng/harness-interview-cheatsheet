# -*- coding: utf-8 -*-
"""demo_20_framework_integration —— 第 20 章：框架集成（LangChain / LlamaIndex / Haystack 样本适配）。

展示什么
--------
1. 三个纯 Python dict 适配函数：``from_langchain_row`` / ``from_llamaindex_node`` /
   ``from_haystack_doc``，把上游框架风格的字段名转成 EVAL 标准列字典；
2. 每个适配后的数据集走 ``evaluate(metrics=["faithfulness", "context_precision"])`` 打印聚合；
3. ``column_map`` 把上游字段名（question / contexts / answer）重映射为标准列；
4. 真实侧接入表：``integrations/`` 实测 15 个文件；haystack 适配位于 llms / embeddings 包装器。

对应讲义：第 20 章 §三 框架样本适配 / §四 字段名映射 / §五 模型侧接入。
真实锚点：``src/ragas/integrations/``（15 个 .py）、``src/ragas/llms/haystack_wrapper.py``、
``src/ragas/embeddings/haystack_wrapper.py``；mini 用 ScriptedJudge / HashEmbedding 替代
真实 llm_factory / embedding_factory，不联网、不调第三方 SDK。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import default_judge, kv, make_embeddings, section  # noqa: E402
from mini_ragas import EvaluationDataset, evaluate  # noqa: E402

#: 真实侧 ``src/ragas/integrations/`` 实测 15 个 .py（part3 源码侦察清单）。
INTEGRATION_FILES = [
    "ag_ui.py",
    "amazon_bedrock.py",
    "griptape.py",
    "helicone.py",
    "__init__.py",
    "langchain.py",
    "langgraph.py",
    "langsmith.py",
    "llama_index.py",
    "opik.py",
    "r2r.py",
    "swarm.py",
    "tracing/__init__.py",
    "tracing/langfuse.py",
    "tracing/mlflow.py",
]


def from_langchain_row(row: dict) -> dict:
    """LangChain 风格：question / contexts / answer / ground_truth。"""
    return {
        "user_input": row["question"],
        "retrieved_contexts": row["contexts"],
        "response": row["answer"],
        "reference": row.get("ground_truth"),
    }


def from_llamaindex_node(node: dict) -> dict:
    """LlamaIndex 风格：node 携带 text / query / response / reference。"""
    return {
        "user_input": node["query"],
        "retrieved_contexts": [node["text"]],
        "response": node["response"],
        "reference": node.get("reference"),
    }


def from_haystack_doc(doc: dict) -> dict:
    """Haystack 风格：Document 列表 + 查询 + 回答。"""
    return {
        "user_input": doc["question"],
        "retrieved_contexts": doc["documents"],
        "response": doc["answer"],
        "reference": doc.get("ground_truth"),
    }


def _eval_row(label: str, row: dict) -> dict:
    dataset = EvaluationDataset.from_list([row])
    result = evaluate(
        dataset,
        judge=default_judge(),
        embeddings=make_embeddings(),
        metrics=["faithfulness", "context_precision"],
    )
    return {"adapter": label, "aggregate": {k: round(v, 6) for k, v in sorted(result.aggregate().items())}}


def main() -> None:
    print("demo_20_framework_integration — 框架样本适配与字段名映射")

    print(section("1. 三种框架风格样本 → 标准列字典"))
    langchain_row = {
        "question": "星舟物流的华南冷链专线连接哪两座城市？",
        "contexts": ["华南冷链专线连接广州与深圳。"],
        "answer": "华南冷链专线连接广州与深圳。",
        "ground_truth": "华南冷链专线连接广州与深圳。",
    }
    llamaindex_node = {
        "query": "自动分拣线每天能处理多少件包裹？",
        "text": "自动分拣线每天可处理十二万件包裹。",
        "response": "自动分拣线每天可处理十二万件包裹。",
        "reference": "自动分拣线每天可处理十二万件包裹。",
    }
    haystack_doc = {
        "question": "冷藏车厢的温控范围是多少？",
        "documents": ["冷藏车厢的温控范围为二到八摄氏度。"],
        "answer": "冷藏车厢的温控范围为二到八摄氏度。",
        "ground_truth": "冷藏车厢的温控范围为二到八摄氏度。",
    }
    print(kv("langchain_adapted", from_langchain_row(langchain_row)))
    print(kv("llamaindex_adapted", from_llamaindex_node(llamaindex_node)))
    print(kv("haystack_adapted", from_haystack_doc(haystack_doc)))

    print(section("2. 适配后分别批量评测"))
    print(kv("langchain_eval", _eval_row("langchain", from_langchain_row(langchain_row))))
    print(kv("llamaindex_eval", _eval_row("llamaindex", from_llamaindex_node(llamaindex_node))))
    print(kv("haystack_eval", _eval_row("haystack", from_haystack_doc(haystack_doc))))

    print(section("3. column_map：上游字段名 → 标准列（方向 {标准列: 用户列名}）"))
    upstream = [{
        "question": "智能调度系统由哪个部门运维？",
        "contexts": ["智能调度系统由信息部运维。"],
        "answer": "智能调度系统由信息部运维。",
    }]
    column_map = {
        "user_input": "question",
        "retrieved_contexts": "contexts",
        "response": "answer",
    }
    dataset = EvaluationDataset.from_list(upstream)
    dataset.remap_column_names(column_map)
    print(kv("remapped_keys", sorted(dataset.samples[0].to_dict().keys())))
    print(kv("standard_columns", ["user_input", "retrieved_contexts", "response", "reference"]))

    print(section("4. 真实侧接入表（只读源码实测口径）"))
    print(kv("integrations_file_count", len(INTEGRATION_FILES)))
    print(kv("integrations_files", INTEGRATION_FILES))
    print(kv("haystack_location", "haystack 不在 integrations/；适配位于 llms/haystack_wrapper.py 与 embeddings/haystack_wrapper.py"))

    print(section("结论"))
    print("- 框架集成只做样本字典到标准列的适配；指标打分链路与上游框架解耦。")
    print("- column_map 方向为 {ragas 标准列: 用户列名}，内部反转后把用户列的值搬到标准列。")
    print("- 真实侧模型侧接入走 llm_factory / embedding_factory；mini 用 ScriptedJudge / HashEmbedding 离线替代。")


if __name__ == "__main__":
    main()
