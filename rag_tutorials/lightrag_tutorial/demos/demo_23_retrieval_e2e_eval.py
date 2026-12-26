# -*- coding: utf-8 -*-
"""第 23 章 检索与端到端评测 —— 五模式检索对比、faithfulness 代理与引用覆盖。

演示机制
--------
同一问题在 naive/local/global/hybrid/mix 五种模式下各跑一次，整理成 ``mode_runs``
交给 ``eval.retrieval_report``，打印每模式证据数、entity/relation/chunk 计数、
token_estimate、dropped、LLM 调用数；再用 ``faithfulness_proxy`` 与
``citation_coverage`` 给出确定性代理指标。

诚实口径（必须先读）
--------------------
- 真实仓库 **没有五模式并排 harness**：``eval_rag_quality.py`` 请求体固定 ``mode=mix``
  （L452），端到端打分不按模式分别跑；
- ``faithfulness`` 由外部 RAGAS 库计算，仓库内无自研忠实度判定；``faithfulness_proxy``
  只是“答案实词被上下文覆盖比例”的 token-overlap 代理，**不是** RAGAS faithfulness。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 模式字面量：``lightrag/base.py`` L96-104（local/global/hybrid/naive/mix/bypass，默认 mix）；
- 评测固定模式：``lightrag/evaluation/eval_rag_quality.py`` L452（"mode": "mix"）；
- RAGAS 指标：``lightrag/evaluation/eval_rag_quality.py`` L162-165。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, section, kv  # noqa: E402
from mini_lightrag import (  # noqa: E402
    QueryParam,
    citation_coverage,
    faithfulness_proxy,
    retrieval_report,
)

QUESTION = "星舟物流的冷链专线与客户配送合同是怎样的？"
ORACLE_KEYWORDS = ["星舟物流", "华南冷链专线", "冷藏车厢"]


def main() -> None:
    print(section("23.1 诚实口径声明"))
    print(kv("question", QUESTION))
    print(kv("oracle_keywords", ORACLE_KEYWORDS))
    print(kv("note", "真实仓库无五模式并排评测 harness；评测脚本固定 mode=mix；faithfulness 由外部 RAGAS 计算"))

    engine, _ = build_engine()
    modes = ["naive", "local", "global", "hybrid", "mix"]
    mode_runs = []
    detail = []
    answers = {}
    sources = {}

    for mode in modes:
        result = engine.query(QUESTION, QueryParam(mode=mode, top_k=10))
        contexts = result.context.contexts
        texts = [e.text for e in contexts]
        hits = sum(1 for t in texts if any(kw in t for kw in ORACLE_KEYWORDS))
        mode_runs.append({
            "mode": mode,
            "retrieved": len(contexts),
            "relevant": hits,
            "hits": hits,
        })
        answers[mode] = result.answer
        sources[mode] = result.sources
        detail.append({
            "mode": mode,
            "retrieved": len(contexts),
            "entities": result.cost.entities_hit,
            "relations": result.cost.relations_hit,
            "chunks": result.cost.chunks_hit,
            "token_estimate": result.context.token_estimate,
            "dropped": result.context.dropped,
            "llm_calls": result.cost.llm_calls,
            "prompt_tokens": result.cost.prompt_tokens,
            "response_tokens": result.cost.response_tokens,
            "faithfulness_proxy": faithfulness_proxy(result.answer, texts),
            "citation_coverage": citation_coverage(result.answer, result.sources),
        })

    print(section("23.2 五模式检索对比表"))
    for row in detail:
        print(kv("mode_run", row))

    print(section("23.3 retrieval_report 汇总"))
    report = retrieval_report(mode_runs)
    print(kv("report", report))
    print(kv("mean_recall", report["mean"]["recall"]))
    print(kv("mean_precision", report["mean"]["precision"]))
    print(kv("retrieved_total", sum(r["retrieved"] for r in mode_runs)))

    print(section("23.4 答案、来源与代理指标边界"))
    print(kv("answers", answers))
    print(kv("sources", sources))
    print(kv("proxy_note", "faithfulness_proxy 为词项覆盖代理，不等于 RAGAS faithfulness；citation_coverage 为字符串出现口径"))
    print(kv("real_eval_scripts", ["eval_rag_quality.py", "offline_retrieval_check.py", "compare_eval_runs.py"]))
    print(kv("real_fixed_mode", "eval_rag_quality.py L452 固定 mode=mix，不按五模式分别打分"))
    print(kv("ragas_metrics", ["faithfulness", "answer_relevance", "context_recall", "context_precision"]))


if __name__ == "__main__":
    main()
