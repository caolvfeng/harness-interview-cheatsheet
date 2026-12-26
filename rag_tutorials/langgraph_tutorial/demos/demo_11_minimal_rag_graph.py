# -*- coding: utf-8 -*-
r"""demo_11_minimal_rag_graph.py —— 第 11 章 最小 RAG 图：retrieve → generate，checkpointer 下多轮 history 累积。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_11
"""
from typing import Annotated, TypedDict

from _support import ScriptedModel, dumps, kv, msg_dicts, real_available, real_ns, retrieve, section

import mini_langgraph as mini


class RagState(TypedDict):
    question: str
    docs: list
    answer: str
    history: Annotated[list, lambda a, b: (a or []) + (b or [])]


def _build(mod, messages_mod):
    def retrieve_node(state: dict) -> dict:
        docs = retrieve(state["question"], k=2)
        return {"docs": docs,
                "history": [messages_mod.AIMessage(content=f"retrieve:{len(docs)}")]}

    def generate_node(state: dict) -> dict:
        model = ScriptedModel([messages_mod.AIMessage(
            content="依据 d_harness：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%")])
        reply = model.invoke([messages_mod.HumanMessage(content=state["question"])])
        return {"answer": reply.content,
                "history": [messages_mod.AIMessage(content=reply.content)]}

    g = mod.StateGraph(RagState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", generate_node)
    g.add_edge(mod.START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def _docs_keys(state: dict) -> list:
    return [d["key"] for d in state.get("docs", [])]


def main() -> None:
    from mini_langgraph import messages as mini_messages

    section("1. mini：一轮检索增强回答（docs keys + answer）")
    g = _build(mini, mini_messages)
    cfg = {"configurable": {"thread_id": "t-rag"}}
    turn1 = g.invoke({"question": "铜价上涨对低压线束单价有什么影响"}, cfg)
    kv("mini turn1 docs", dumps(_docs_keys(turn1)))
    kv("mini turn1 answer", turn1["answer"])
    kv("mini turn1 history", dumps(msg_dicts(turn1["history"])))

    section("2. mini：同线程第二轮追问，history 沿检查点累积")
    turn2 = g.invoke({"question": "那 BOM 里电子电器占比是多少"}, cfg)
    kv("mini turn2 docs", dumps(_docs_keys(turn2)))
    kv("mini turn2 answer", turn2["answer"])
    kv("mini turn2 history 条数", len(turn2["history"]))
    kv("mini turn2 history", dumps(msg_dicts(turn2["history"])))

    section("3. 真实 langgraph 对照：docs keys / answer / history 角色序列对齐")
    if real_available():
        try:
            from langchain_core import messages as real_messages
            mod = real_ns()
            rg = _build(mod, real_messages)
            r1 = rg.invoke({"question": "铜价上涨对低压线束单价有什么影响"}, cfg)
            r2 = rg.invoke({"question": "那 BOM 里电子电器占比是多少"}, cfg)
            kv("real turn1 docs", dumps(_docs_keys(r1)))
            kv("real turn1 answer", r1["answer"])
            kv("real turn2 history 条数", len(r2["history"]))
            kv("same turn1 docs", _docs_keys(r1) == _docs_keys(turn1))
            kv("same turn1 answer", r1["answer"] == turn1["answer"])
            kv("same history 条数", len(r2["history"]) == len(turn2["history"]))
            kv("same history 角色序列",
               [m["role"] for m in msg_dicts(r2["history"])] == [m["role"] for m in msg_dicts(turn2["history"])])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
