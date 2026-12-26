# -*- coding: utf-8 -*-
r"""demo_16_multisource_routing.py —— 第 16 章 路由与多源：按意图分发到 vector / bm25 / metadata，未知默认 bm25。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_16
"""
import operator
from typing import Annotated, TypedDict

from _support import COST_CORPUS, dumps, kv, real_available, real_ns, retrieve, section, vec_search

import mini_langgraph as mini


class RouteState(TypedDict):
    question: str
    source: str
    docs: list
    answer: str
    log: Annotated[list, operator.add]


def _classify(state: dict) -> str:
    q = state["question"]
    if "向量" in q or "语义" in q:
        return "vector"
    if "关键词" in q or "精确" in q:
        return "bm25"
    if "2026" in q or "采购" in q or "材料" in q:
        return "metadata"
    return "bm25"  # 未知意图默认 bm25


def _build(mod):
    by_key = {d["key"]: d for d in COST_CORPUS}

    def vector_node(state: dict) -> dict:
        docs = [dict(by_key[k], score=score) for k, score in vec_search(state["question"], k=2)]
        return {"docs": docs, "source": "vector", "log": ["vector"]}

    def bm25_node(state: dict) -> dict:
        docs = retrieve(state["question"], k=2)
        return {"docs": docs, "source": "bm25", "log": ["bm25"]}

    def metadata_node(state: dict) -> dict:
        docs = [dict(d) for d in COST_CORPUS if d["year"] == 2026 and d["dept"] == "采购"]
        return {"docs": docs, "source": "metadata", "log": ["metadata"]}

    def answer(state: dict) -> dict:
        keys = [d["key"] for d in state["docs"]]
        return {"answer": f"依据 {state['source']} 源命中：{', '.join(keys)}", "log": ["answer"]}

    g = mod.StateGraph(RouteState)
    g.add_node("vector", vector_node)
    g.add_node("bm25", bm25_node)
    g.add_node("metadata", metadata_node)
    g.add_node("answer", answer)
    g.add_conditional_edges(mod.START, _classify,
                            {"vector": "vector", "bm25": "bm25", "metadata": "metadata"})
    g.add_edge("vector", "answer")
    g.add_edge("bm25", "answer")
    g.add_edge("metadata", "answer")
    g.add_edge("answer", mod.END)
    return g.compile()


def _run(mod, question: str) -> dict:
    out = _build(mod).invoke({"question": question, "source": "", "docs": [], "answer": "", "log": []})
    return {"source": out["source"], "docs": [d["key"] for d in out["docs"]], "answer": out["answer"]}


def main() -> None:
    queries = [
        ("vector 语义", "用语义向量检索铜价线束成本依据"),
        ("bm25 关键词", "用关键词精确找供应商报价差异"),
        ("metadata 元数据", "找 2026 年采购类成本资料"),
        ("未知默认", "食堂菜单价格"),
    ]
    section("1. mini：四条意图分别路由到 vector / bm25 / metadata / 默认 bm25")
    mini_results = []
    for label, q in queries:
        r = _run(mini, q)
        mini_results.append(r)
        kv(label, dumps(r))

    section("2. 真实 langgraph 对照：路由来源与命中 docs keys 对齐")
    if real_available():
        try:
            mod = real_ns()
            for (label, q), m in zip(queries, mini_results):
                r = _run(mod, q)
                kv(label, dumps(r))
                kv(f"{label} same source", r["source"] == m["source"])
                kv(f"{label} same docs", r["docs"] == m["docs"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
