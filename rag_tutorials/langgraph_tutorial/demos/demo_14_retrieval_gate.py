# -*- coding: utf-8 -*-
r"""demo_14_retrieval_gate.py —— 第 14 章 检索质量门控：分数阈值 pass，不足重检一次，仍不足 abort 兜底。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_14
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, retrieve, section

import mini_langgraph as mini


GATE_THRESHOLD = 3.0


class GateState(TypedDict):
    question: str
    docs: list
    answer: str
    attempts: int
    gate: str
    best_score: float
    log: Annotated[list, operator.add]


def _decide(state: dict) -> str:
    if state["best_score"] >= GATE_THRESHOLD:
        return "pass"
    if state["attempts"] < 2:
        return "retry"
    return "abort"


def _build(mod):
    def search(state: dict) -> dict:
        k = 3 if state["attempts"] == 0 else 4
        docs = retrieve(state["question"], k=k)
        best = docs[0]["score"] if docs else 0.0
        return {"docs": docs, "best_score": best, "attempts": state["attempts"] + 1,
                "log": [f"search(k={k})"]}

    def pass_answer(state: dict) -> dict:
        doc = state["docs"][0]
        return {"gate": "pass", "answer": f"依据 {doc['key']}：{doc['text'][:24]}", "log": ["answer"]}

    def fallback(_s: dict) -> dict:
        return {"gate": "abort", "answer": "无法从成本知识库找到可靠依据，需人工确认", "log": ["fallback"]}

    g = mod.StateGraph(GateState)
    g.add_node("search", search)
    g.add_node("answer_pass", pass_answer)
    g.add_node("fallback", fallback)
    g.add_edge(mod.START, "search")
    g.add_conditional_edges("search", _decide, {"pass": "answer_pass", "retry": "search", "abort": "fallback"})
    g.add_edge("answer_pass", mod.END)
    g.add_edge("fallback", mod.END)
    return g.compile()


def _run(mod, question: str) -> dict:
    return _build(mod).invoke({"question": question, "docs": [], "answer": "", "attempts": 0,
                               "gate": "", "best_score": 0.0, "log": []})


def _summary(state: dict) -> dict:
    return {"question": state["question"], "best_score": state["best_score"],
            "attempts": state["attempts"], "gate": state["gate"],
            "docs": [d["key"] for d in state["docs"]], "answer": state["answer"]}


def main() -> None:
    section(f"1. mini：门控阈值 score >= {GATE_THRESHOLD}；两条问题分别走 pass / abort")
    queries = ["铜价对线束的影响", "食堂菜单价格"]
    mini_results = [_summary(_run(mini, q)) for q in queries]
    for r in mini_results:
        kv("mini", dumps(r))

    section("2. 真实 langgraph 对照：attempts、gate 与 best_score 对齐")
    if real_available():
        try:
            mod = real_ns()
            for q, m in zip(queries, mini_results):
                r = _summary(_run(mod, q))
                kv("real", dumps(r))
                kv("same gate", r["gate"] == m["gate"])
                kv("same attempts", r["attempts"] == m["attempts"])
                kv("same best_score", r["best_score"] == m["best_score"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
