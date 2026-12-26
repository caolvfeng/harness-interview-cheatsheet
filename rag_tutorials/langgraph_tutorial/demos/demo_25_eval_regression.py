# -*- coding: utf-8 -*-
r"""demo_25_eval_regression.py —— 第 25 章 评测与回归：小型评测集跑 hit@k / 关键词包含 /  grounded，再用两个退化场景演示指标回归。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_25
"""
from typing import TypedDict

from _support import (
    COST_CORPUS, dumps, kv, real_available, real_ns, retrieve, section,
)

import mini_langgraph as mini


class EvalState(TypedDict):
    """query 原始问题；docs 命中文档；answer 生成答案。"""
    query: str
    docs: list
    answer: str


# ───────────────────────────── 离线评测集（虚构成本工程场景） ─────────────────────────────

EVAL_CASES: list[dict] = [
    {"q": "线束铜价怎么调价", "key": "d_harness", "kw": "线束"},
    {"q": "铝合金冲压件轻量化焊接成本", "key": "d_alum", "kw": "铝合金"},
    {"q": "BOM 锂价 毛利 传感器", "key": "d_bom", "kw": "BOM"},
    {"q": "报价 线束 调价 良率", "key": "d_quote", "kw": "报价"},
    {"q": "碳酸锂回落后动力电池成本预测", "key": "d_pred", "kw": "预测"},
    {"q": "出口件可循环包装返空运费", "key": "d_logi", "kw": "包装"},
    {"q": "钢板件和铝合金件单价对比", "key": "d_alum", "kw": "轻"},
]


def build_graph(mod, k: int, degraded_answer: bool = False):
    """retrieve → generate；k 为检索条数，degraded_answer 模拟生成端丢引用的退化版本。"""

    def retrieve_node(state: dict) -> dict:
        return {"docs": retrieve(state["query"], k=k)}

    def generate_node(state: dict) -> dict:
        docs = state.get("docs") or []
        if degraded_answer or not docs:
            answer = f"未给出可靠依据：{state['query']}"
        else:
            keys = "、".join(d["key"] for d in docs)
            snippets = "；".join(d["text"][:10] for d in docs)
            answer = f"依据 {keys}：{snippets}"
        return {"answer": answer}

    g = mod.StateGraph(EvalState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", generate_node)
    g.add_edge(mod.START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", mod.END)
    return g.compile()


def evaluate(compiled, cases: list[dict]) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    for case in cases:
        out = compiled.invoke({"query": case["q"], "docs": [], "answer": ""})
        keys = [d["key"] for d in out["docs"]]
        answer = out["answer"]
        rows.append({
            "q": case["q"],
            "expect": case["key"],
            "docs": keys,
            "hit": case["key"] in keys,
            "contain": case["kw"] in answer,
            "grounded": "依据 d_" in answer,
        })
    n = len(rows)
    agg = {
        "hit": f"{sum(r['hit'] for r in rows)}/{n}",
        "contain": f"{sum(r['contain'] for r in rows)}/{n}",
        "grounded": f"{sum(r['grounded'] for r in rows)}/{n}",
    }
    return rows, agg


def _count(agg: dict, key: str) -> int:
    return int(agg[key].split("/")[0])


def _delta(base: dict, other: dict) -> dict:
    return {k: _count(base, k) - _count(other, k) for k in base}


def main() -> None:
    section("1. 评测集概览")
    kv("cases", len(EVAL_CASES))
    kv("corpus_docs", len(COST_CORPUS))
    kv("metrics", ["hit@k(期望文档是否进检索集)", "contain(答案必含关键词)", "grounded(答案是否带依据引用)"])
    kv("case_keys", [c["key"] for c in EVAL_CASES])

    section("2. 基线评测（k=2，带引用生成）")
    base_compiled = build_graph(mini, k=2)
    base_rows, base_agg = evaluate(base_compiled, EVAL_CASES)
    for row in base_rows:
        kv("case", dumps(row))
    kv("mini 汇总", dumps(base_agg))

    section("3. 回归 A：检索收窄到 k=1（首条外的候选被丢弃）")
    a_compiled = build_graph(mini, k=1)
    a_rows, a_agg = evaluate(a_compiled, EVAL_CASES)
    for row in a_rows:
        kv("case", dumps(row))
    kv("mini 汇总", dumps(a_agg))
    kv("mini 差值(基线-A)", dumps(_delta(base_agg, a_agg)))

    section("4. 回归 B：生成端退化（答案丢引用、不挂依据）")
    b_compiled = build_graph(mini, k=2, degraded_answer=True)
    b_rows, b_agg = evaluate(b_compiled, EVAL_CASES)
    for row in b_rows:
        kv("case", dumps(row))
    kv("mini 汇总", dumps(b_agg))
    kv("mini 差值(基线-B)", dumps(_delta(base_agg, b_agg)))
    kv("mini 回归判定", any(_count(base_agg, k) > _count(b_agg, k) for k in base_agg))

    section("5. 真实 langgraph 对照（同一份评测集与同一判定口径）")
    if real_available():
        try:
            r_base = build_graph(real_ns(), k=2)
            _, r_base_agg = evaluate(r_base, EVAL_CASES)
            r_a = build_graph(real_ns(), k=1)
            _, r_a_agg = evaluate(r_a, EVAL_CASES)
            r_b = build_graph(real_ns(), k=2, degraded_answer=True)
            _, r_b_agg = evaluate(r_b, EVAL_CASES)
            kv("real 基线汇总", dumps(r_base_agg))
            kv("real 回归A 汇总", dumps(r_a_agg))
            kv("real 回归B 汇总", dumps(r_b_agg))
            kv("real 回归A 差值", dumps(_delta(r_base_agg, r_a_agg)))
            kv("real 回归B 差值", dumps(_delta(r_base_agg, r_b_agg)))
            kv("same 基线", r_base_agg == base_agg)
            kv("same 回归A", r_a_agg == a_agg)
            kv("same 回归B", r_b_agg == b_agg)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    else:
        kv("real", "不可用（请在 .venv 下运行）")

    section("6. 回归结论")
    kv("基线 grounded", base_agg["grounded"])
    kv("退化B grounded", b_agg["grounded"])
    dropped = [k for k in base_agg if _count(base_agg, k) > _count(b_agg, k)]
    kv("退化B 下降指标", dropped)
    kv("regression", bool(dropped))


if __name__ == "__main__":
    main()
