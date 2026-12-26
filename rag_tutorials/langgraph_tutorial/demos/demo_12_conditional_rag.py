# -*- coding: utf-8 -*-
r"""demo_12_conditional_rag.py —— 第 12 章 条件检索：寒暄直接回答，事实问题走 retrieve，空结果兜底。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_12
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, retrieve, section

import mini_langgraph as mini


class RagState(TypedDict):
    question: str
    docs: list
    answer: str
    retrieved: int
    log: Annotated[list, operator.add]


GREETING_WORDS = ("你好", "谢谢", "hi", "你好吗", "再见")


def _route(state: dict) -> str:
    q = state["question"]
    if any(word in q for word in GREETING_WORDS):
        return "direct"
    return "retrieve"


def _build(mod):
    def direct(_s: dict) -> dict:
        return {"answer": "你好，这里是成本工程问答助手，请问有什么具体成本问题？",
                "log": ["direct"]}

    def retrieve_node(state: dict) -> dict:
        docs = retrieve(state["question"], k=2)
        return {"docs": docs, "retrieved": len(docs), "log": ["retrieve"]}

    def generate(state: dict) -> dict:
        if not state.get("docs"):
            return {"answer": "未检索到可靠依据，建议人工确认", "log": ["generate"]}
        docs = state["docs"]
        return {"answer": f"依据 {docs[0]['key']}：{docs[0]['text'][:24]}", "log": ["generate"]}

    g = mod.StateGraph(RagState)
    g.add_node("direct", direct)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", generate)
    g.add_conditional_edges(mod.START, _route, {"direct": "direct", "retrieve": "retrieve"})
    g.add_edge("retrieve", "generate")
    g.add_edge("direct", mod.END)
    g.add_edge("generate", mod.END)
    return g.compile()


def _run(mod, query: str) -> dict:
    return _build(mod).invoke({"question": query, "docs": [], "answer": "", "retrieved": 0, "log": []})


def _summary(state: dict) -> dict:
    return {"path": state["log"], "retrieved": state["retrieved"],
            "docs": [d["key"] for d in state["docs"]], "answer": state["answer"]}


def main() -> None:
    queries = [
        ("寒暄", "你好，谢谢"),
        ("事实问题", "铜价对线束单价有什么影响"),
        ("空检索", "量子引力和弦理论"),
    ]
    section("1. mini：三条路径（direct / retrieve / 空结果兜底）")
    mini_results = []
    for label, q in queries:
        out = _run(mini, q)
        mini_results.append(_summary(out))
        kv(label, dumps(_summary(out)))

    section("2. 真实 langgraph 对照：路径序列、检索次数与 docs keys 对齐")
    if real_available():
        try:
            mod = real_ns()
            for (label, q), m in zip(queries, mini_results):
                r = _summary(_run(mod, q))
                kv(label, dumps(r))
                kv(f"{label} same path", r["path"] == m["path"])
                kv(f"{label} same docs", r["docs"] == m["docs"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
