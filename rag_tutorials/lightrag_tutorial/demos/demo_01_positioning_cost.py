# -*- coding: utf-8 -*-
"""第 1 章 定位与成本模型：GraphRAG 离线社区报告 vs LightRAG 按需检索的 LLM 调用与
上下文 token 对照。纯记账模型：不调真模型，所有调用数 / token 都按公式与 mini 实测
估算口径给出，明确标注「教学模型，非实测」。

演示机制
--------
1. Microsoft GraphRAG 式路线：离线阶段对每个片段做实体 / 关系抽取，并在社区划分后
   逐社区生成报告；查询阶段复用离线报告，查询本身只做生成；
2. LightRAG 按需路线：不做社区聚类、不生成离线社区报告，每次查询按 local / global /
   hybrid / mix 路径从图谱与片段实时取上下文，查询阶段才付检索与生成成本；
3. 同一 4 篇虚构语料上，用公式记账两条路线在 N 次查询下的累计调用数与上下文 token。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 成本定位：``README.md`` 明确 "does not rely on inefficient community reports"；
- 真实侧无 Leiden / 社区检测、无社区报告生成：``lightrag/kg/networkx_impl.py``；
- 查询上下文预算：``lightrag/operate.py`` 中 entity 6000 / relation 8000 / 总额度
  30000 的子预算口径。

口径说明：mini 的 token 为 ``estimate_tokens`` 字符近似（中文 1 字、其余 4 字符），
不可与真实侧 tiktoken 精确分词结果直接比较；本案例不产生任何真实模型调用。
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import QueryParam

# 教学模型常量（非真实侧实测；仅用于公式记账）
EXTRACT_CALLS_PER_CHUNK = 2        # 每块实体 + 关系两次抽取调用
ENTITIES_PER_COMMUNITY = 10        # 教学模型：每 10 个实体归一个社区
GEN_CALLS_PER_QUERY_GRAPHRAG = 1   # GraphRAG 查询阶段复用报告，一次生成
CALLS_PER_QUERY_LIGHTRAG = 2       # 关键词抽取 1 次 + 生成 1 次（mini 记账口径）


def main() -> None:
    engine, stats = S.build_engine()
    baseline = engine.astats()

    print(S.section("1.1 记账基线（mini 4 篇虚构语料实测）"))
    print(S.kv("documents", baseline["documents"]))
    print(S.kv("chunks", baseline["chunks"]))
    print(S.kv("entities", baseline["entities"]))
    print(S.kv("relations", baseline["relations"]))
    print(S.kv("model_note", "教学模型，非实测；调用数为公式记账，token 为 mini 估算口径"))

    # GraphRAG 式离线固定成本（公式记账）
    chunks = baseline["chunks"]
    entities = baseline["entities"]
    extract_calls = chunks * EXTRACT_CALLS_PER_CHUNK
    communities = math.ceil(entities / ENTITIES_PER_COMMUNITY)
    report_calls = communities
    offline_calls = extract_calls + report_calls
    print(S.section("1.2 GraphRAG 式离线固定成本（一次性，查询前支付）"))
    print(S.kv("extract_calls", {"chunks": chunks, "calls_per_chunk": EXTRACT_CALLS_PER_CHUNK,
                                 "calls": extract_calls}))
    print(S.kv("community_report_calls", {"communities": communities, "calls": report_calls}))
    print(S.kv("offline_fixed_calls", offline_calls))

    # LightRAG 按需路线：五种模式的上下文 token 实测（mini 估算口径）
    question = "冷链专线与调度系统"
    print(S.section("1.3 LightRAG 按需路线：各模式单次查询上下文 token（mini 实测）"))
    mode_tokens: dict[str, int] = {}
    for mode in ["naive", "local", "global", "hybrid", "mix"]:
        result = engine.query(question, QueryParam(mode=mode, top_k=10))
        mode_tokens[mode] = result.context.token_estimate
        print(S.kv(mode, {"entries": len(result.context.contexts),
                          "context_tokens": result.context.token_estimate,
                          "llm_calls": result.cost.llm_calls}))

    # 累计调用数对照：N 次查询
    print(S.section("1.4 累计 LLM 调用数对照（N 次查询，公式记账）"))
    for n_queries in (1, 10, 100):
        graphrag_total = offline_calls + n_queries * GEN_CALLS_PER_QUERY_GRAPHRAG
        lightrag_total = n_queries * CALLS_PER_QUERY_LIGHTRAG
        print(S.kv(f"queries={n_queries}", {
            "graphrag_total_calls": graphrag_total,
            "lightrag_total_calls": lightrag_total,
            "lightrag_saves": graphrag_total - lightrag_total,
        }))

    print(S.section("1.5 结论（教学口径）"))
    print(S.kv("positioning", "LightRAG 不建离线社区报告；查询越少、语料越大，离线固定成本越难摊薄，按需检索的边际成本优势越明显"))
    print(S.kv("note", "语料规模扩大后，GraphRAG 式离线抽取与社区报告成本随文档数增长；本案例未联网核验第三方产品 benchmark 数字"))


if __name__ == "__main__":
    main()
