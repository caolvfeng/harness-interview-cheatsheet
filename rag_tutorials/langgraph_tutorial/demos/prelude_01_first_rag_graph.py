# -*- coding: utf-8 -*-
r"""prelude_01_first_rag_graph.py —— 前置课 0.3 / 0.4：一张最小 RAG 图（retrieve → generate）。

同一份状态 schema、同一组节点函数，分别用 mini_langgraph 与真实 langgraph 1.3.6 编译运行，
对比两侧最终 State：query / docs / answer 完全一致。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check prelude_01
"""
from typing import Annotated, Any, TypedDict

from _support import ScriptedModel, msg_dicts, real_available, retrieve, section, kv


class RAGState(TypedDict):
    query: str
    docs: list
    answer: str
    history: Annotated[list, lambda a, b: (a or []) + (b or [])]


def retrieve_node(state: dict) -> dict:
    docs = retrieve(state["query"], k=2)
    return {"docs": docs, "history": [f"retrieve:{len(docs)}"]}


def build_rl_check(model_cls, messages_mod):
    """generate 节点：脚本化模型对「问题 + 证据」给出答案（闭包携带 messages_mod，兼容真实/迷你消息类）。"""
    def generate_node(state: dict) -> dict:
        docs = state.get("docs") or []
        ctx = "\n".join(f"[{i + 1}] {d['key']}: {d['text'][:24]}" for i, d in enumerate(docs))
        model = ScriptedModel([messages_mod.AIMessage(content=f"依据 {docs[0]['key']}：{docs[0]['text'][:18]}")])
        reply = model.invoke([messages_mod.HumanMessage(content=f"问题：{state['query']}\n证据：\n{ctx}")])
        return {"answer": reply.content, "history": ["generate"]}
    return generate_node


def run_mini(query: str) -> dict:
    from mini_langgraph import END, START, StateGraph
    from mini_langgraph import messages as mini_messages

    g = StateGraph(RAGState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", build_rl_check(None, mini_messages))
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", END)
    return g.compile().invoke({"query": query})


def run_real(query: str) -> dict | None:
    if not real_available():
        return None
    from langgraph.graph import END, START, StateGraph
    from langchain_core import messages as real_messages

    g = StateGraph(RAGState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", build_rl_check(None, real_messages))
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", END)
    return g.compile().invoke({"query": query})


def main() -> None:
    query = "铜价 线束"
    section("1. 最小 RAG 图（mini_langgraph）")
    mini_out = run_mini(query)
    kv("graph", "START -> retrieve -> generate -> END")
    kv("query", mini_out["query"])
    kv("docs", [(d["key"], d["score"]) for d in mini_out["docs"]])
    kv("answer", mini_out["answer"])
    kv("history", mini_out["history"])

    section("2. 真实 langgraph 1.3.6 对照")
    real_out = run_real(query)
    if real_out is None:
        kv("real", "不可用（请在 .venv 下运行）")
    else:
        kv("docs", [(d["key"], d["score"]) for d in real_out["docs"]])
        kv("answer", real_out["answer"])
        kv("history", real_out["history"])
        kv("same_answer", real_out["answer"] == mini_out["answer"])
        kv("same_docs", [(d["key"], d["score"]) for d in real_out["docs"]] == [(d["key"], d["score"]) for d in mini_out["docs"]])
        kv("same_state", {k: real_out[k] for k in ("query", "answer", "history")} == {k: mini_out[k] for k in ("query", "answer", "history")})

    section("3. 读图：这条链路为什么天然是图")
    kv("step0", "START -> retrieve（读 query，写 docs + history）")
    kv("step1", "retrieve -> generate（读 docs，写 answer + history）")
    kv("step2", "generate -> END（没有后续任务，图结束）")
    kv("state_keys", sorted(mini_out.keys()))


if __name__ == "__main__":
    main()