# -*- coding: utf-8 -*-
r"""demo_13_query_rewrite.py —— 第 13 章 查询改写与多轮：上下文补全省略问句，跨轮 docs 按 key 去重。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_13
"""
import operator
from typing import Annotated, TypedDict

from _support import ScriptedModel, dumps, kv, last_text, msg_dicts, real_available, real_ns, retrieve, section

import mini_langgraph as mini


class QState(TypedDict):
    messages: Annotated[list, lambda a, b: (a or []) + (b or [])]
    rewritten_query: str
    docs: list
    log: Annotated[list, operator.add]


def _build(mod, messages_mod, replies):
    model = ScriptedModel(replies)

    def rewrite(state: dict) -> dict:
        last = last_text(state["messages"])
        reply = model.invoke([messages_mod.HumanMessage(content=last)])
        return {"rewritten_query": reply.content, "log": ["rewrite"]}

    def retrieve_node(state: dict) -> dict:
        fresh = retrieve(state["rewritten_query"], k=2)
        merged = list(state.get("docs", []))
        seen = {d["key"] for d in merged}
        for d in fresh:
            if d["key"] not in seen:
                merged.append(d)
                seen.add(d["key"])
        return {"docs": merged, "log": ["retrieve"]}

    g = mod.StateGraph(QState)
    g.add_node("rewrite", rewrite)
    g.add_node("retrieve", retrieve_node)
    g.add_edge(mod.START, "rewrite")
    g.add_edge("rewrite", "retrieve")
    g.add_edge("retrieve", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def _keys(state: dict) -> list:
    return [d["key"] for d in state["docs"]]


def main() -> None:
    from mini_langgraph import messages as mini_messages

    section("1. mini：多轮改写（首轮主题 → 次轮省略问句被补全为完整查询）")
    replies = [
        mini_messages.AIMessage(content="铜价上涨对低压线束单价有什么影响"),
        mini_messages.AIMessage(content="铝合金冲压件比钢板件成本如何"),
    ]
    g = _build(mini, mini_messages, replies)
    cfg = {"configurable": {"thread_id": "t-rewrite"}}
    t1 = g.invoke({"messages": [mini_messages.HumanMessage(content="铜价上涨对低压线束单价有什么影响")],
                   "rewritten_query": "", "docs": [], "log": []}, cfg)
    kv("mini turn1 rewritten", t1["rewritten_query"])
    kv("mini turn1 docs", dumps(_keys(t1)))
    t2 = g.invoke({"messages": [mini_messages.HumanMessage(content="那铝件呢？")]}, cfg)
    kv("mini turn2 rewritten", t2["rewritten_query"])
    kv("mini turn2 docs（去重后）", dumps(_keys(t2)))
    kv("mini turn2 messages", dumps(msg_dicts(t2["messages"])))

    section("2. 真实 langgraph 对照：改写查询与去重 docs keys 对齐")
    if real_available():
        try:
            from langchain_core import messages as real_messages
            mod = real_ns()
            real_replies = [
                real_messages.AIMessage(content="铜价上涨对低压线束单价有什么影响"),
                real_messages.AIMessage(content="铝合金冲压件比钢板件成本如何"),
            ]
            rg = _build(mod, real_messages, real_replies)
            r1 = rg.invoke({"messages": [real_messages.HumanMessage(content="铜价上涨对低压线束单价有什么影响")],
                            "rewritten_query": "", "docs": [], "log": []}, cfg)
            r2 = rg.invoke({"messages": [real_messages.HumanMessage(content="那铝件呢？")]}, cfg)
            kv("real turn1 rewritten", r1["rewritten_query"])
            kv("real turn2 rewritten", r2["rewritten_query"])
            kv("real turn2 docs", dumps(_keys(r2)))
            kv("same turn2 rewritten", r2["rewritten_query"] == t2["rewritten_query"])
            kv("same turn2 docs", _keys(r2) == _keys(t2))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
