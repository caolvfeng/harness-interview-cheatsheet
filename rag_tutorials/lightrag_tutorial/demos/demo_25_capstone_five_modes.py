# -*- coding: utf-8 -*-
"""第 25 章 综合案例 —— 混合文档建图，同一问题五种模式的答案、来源与成本。

演示机制
--------
4 篇固定语料（分拨 / 冷链专线 / 客户合同 / 调度系统四类风格文字）建图后，同一问题
在 naive/local/global/hybrid/mix 五种模式下各跑一次，汇总：答案、来源条数、
实体 / 关系 / 片段命中数、prompt/response token、LLM 调用数，以及一张总成本表。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 插入主入口：``lightrag/lightrag.py`` L3406-3413（ainsert 固定分块）；
- 查询完整结果：``lightrag/lightrag.py`` L6862-6866（aquery_data 返回模式 / 关键词 / 上下文）；
- 五模式路径：``lightrag/operate.py``（naive 纯向量；local 低层级关键词；global
  高层级关键词；hybrid=local+global；mix=hybrid+naive 片段）。

口径边界：mini 生成走 QUERY 角色脚本 LLM；token 为教学字符估算，不可与 tiktoken 精确
分词数值直接比较；快照只记 mini 离线输出。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import CORPUS, build_engine, section, kv, stat_line  # noqa: E402
from mini_lightrag import QueryParam  # noqa: E402

QUESTION = "星舟物流的冷链专线与客户配送合同是怎样的？"
MODES = ["naive", "local", "global", "hybrid", "mix"]


def main() -> None:
    print(section("25.1 混合文档建图基线"))
    engine, _ = build_engine()
    print(stat_line(engine))
    print(kv("question", QUESTION))
    print(kv("corpus_docs", [d["doc_id"] for d in CORPUS]))

    print(section("25.2 五模式答案与命中明细"))
    rows = []
    sources = {}
    for mode in MODES:
        result = engine.query(QUESTION, QueryParam(mode=mode, top_k=10))
        sources[mode] = result.sources
        rows.append({
            "mode": mode,
            "answer": result.answer,
            "sources": len(result.sources),
            "entities": result.cost.entities_hit,
            "relations": result.cost.relations_hit,
            "chunks": result.cost.chunks_hit,
            "context_items": len(result.context.contexts),
            "token_estimate": result.context.token_estimate,
            "dropped": result.context.dropped,
            "prompt_tokens": result.cost.prompt_tokens,
            "response_tokens": result.cost.response_tokens,
            "llm_calls": result.cost.llm_calls,
        })
    for row in rows:
        print(kv("mode_run", row))

    print(section("25.3 总成本表（5 模式 × 成本口径）"))
    cost_table = [
        {
            "mode": row["mode"],
            "prompt_tokens": row["prompt_tokens"],
            "response_tokens": row["response_tokens"],
            "llm_calls": row["llm_calls"],
            "context_items": row["context_items"],
        }
        for row in rows
    ]
    for row in cost_table:
        print(kv("cost_row", row))

    totals = {
        "prompt_tokens": sum(r["prompt_tokens"] for r in rows),
        "response_tokens": sum(r["response_tokens"] for r in rows),
        "llm_calls": sum(r["llm_calls"] for r in rows),
        "context_items": sum(r["context_items"] for r in rows),
    }
    print(kv("cost_totals", totals))

    print(section("25.4 来源清单与口径边界"))
    print(kv("sources", sources))
    print(kv("token_note", "mini token 为字符估算（中文单字、其余 4 字符），不可与 tiktoken 精确分词数值直接比较"))
    print(kv("answer_note", "答案来自 QUERY 角色脚本 LLM；快照只记 mini 离线输出，不编造真实模型运行结果"))


if __name__ == "__main__":
    main()
