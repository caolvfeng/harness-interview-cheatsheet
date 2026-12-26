# -*- coding: utf-8 -*-
r"""prelude_02_repo_map_state_reducer.py —— 前置课 0.1 / 0.2：仓库地图、State schema 与 reducer 直觉。

演示：一个普通字段 + 一个 operator.add 字段 + 一个 add_messages 字段，两个节点并行写；
- 普通 LastValue 字段同一步写两次会 InvalidUpdateError；
- reducer 字段按序折叠；messages 按 id 合账。
并对照真实 langgraph 的同名对象与版本。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check prelude_02
"""
import importlib
import operator
from typing import Annotated, TypedDict

from _support import kv, real_available, real_ns, section


class Ticket(TypedDict):
    ticket_id: str
    tags: Annotated[list, operator.add]
    notes: Annotated[list, lambda a, b: a + b]


def node_a(state: dict) -> dict:
    return {"tags": ["线束"], "notes": ["A: 核价"], "ticket_id": "T-2026-001"}


def node_b(state: dict) -> dict:
    return {"tags": ["铜价"], "notes": ["B: 调价条款"]}


def run_parallel(mod) -> dict:
    g = mod.StateGraph(Ticket)
    g.add_node("a", node_a)
    g.add_node("b", node_b)
    g.add_edge(mod.START, "a")
    g.add_edge(mod.START, "b")
    g.add_edge("a", mod.END)
    g.add_edge("b", mod.END)
    return g.compile().invoke({"ticket_id": "", "tags": [], "notes": []})


def run_conflict(mod) -> str:
    class Bad(TypedDict):
        x: int

    g = mod.StateGraph(Bad)
    g.add_node("a", lambda s: {"x": 1})
    g.add_node("b", lambda s: {"x": 2})
    g.add_edge(mod.START, "a")
    g.add_edge(mod.START, "b")
    g.add_edge("a", mod.END)
    g.add_edge("b", mod.END)
    try:
        g.compile().invoke({"x": 0})
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).splitlines()[0]
        return f"{type(exc).__name__}: {msg[:110]}"


def run_messages(mod, messages_mod) -> dict:
    class S(TypedDict):
        messages: Annotated[list, mod.add_messages]

    def bot(state: dict) -> dict:
        last = state["messages"][-1]
        return {"messages": [messages_mod.AIMessage(content=f"已收到：{last.content}")]}

    g = mod.StateGraph(S)
    g.add_node("bot", bot)
    g.add_edge(mod.START, "bot")
    g.add_edge("bot", mod.END)
    c = g.compile(checkpointer=mod.InMemorySaver())
    cfg = {"configurable": {"thread_id": "ticket-thread"}}
    out1 = c.invoke({"messages": [messages_mod.HumanMessage(content="铜价上涨怎么调价", id="m-1")]}, cfg)
    # 同一线程继续追加（带 reducer 的 messages 字段会与检查点里的历史按 id 合账）
    out2 = c.invoke({"messages": [messages_mod.HumanMessage(content="铝件呢", id="m-2")]}, cfg)
    return {"turn1_types": [m.type for m in out1["messages"]], "turn2_types": [m.type for m in out2["messages"]],
            "turn2_last": out2["messages"][-1].content}


def main() -> None:
    import mini_langgraph as mini
    from mini_langgraph import messages as mini_messages

    section("1. 版本与模块地图")
    kv("mini_langgraph.__version__", mini.__version__)
    kv("mini modules", ["errors", "types", "channels", "messages", "graph", "checkpointer", "store", "prebuilt", "tools", "config"])
    if real_available():
        import langgraph
        from importlib.metadata import version
        kv("real langgraph", version("langgraph"))
        kv("real langchain-core", version("langchain-core"))
        kv("real modules", ["langgraph.graph", "langgraph.pregel", "langgraph.channels", "langgraph.checkpoint", "langgraph.store", "langgraph.prebuilt", "langgraph.types", "langgraph.config"])
        kv("real checkpoint", version("langgraph-checkpoint"))
        kv("real prebuilt", version("langgraph-prebuilt"))

    section("2. 同一超步两个节点写同一 LastValue 字段 → 冲突")
    kv("mini", run_conflict(mini))
    if real_available():
        kv("real", run_conflict(real_ns()))

    section("3. reducer 字段并行写：operator.add 折叠")
    m = run_parallel(mini)
    kv("mini", {"ticket_id": m["ticket_id"], "tags": m["tags"], "notes": m["notes"]})
    if real_available():
        r = run_parallel(real_ns())
        kv("real", {"ticket_id": r["ticket_id"], "tags": r["tags"], "notes": r["notes"]})
        kv("same", (m["ticket_id"], m["tags"], m["notes"]) == (r["ticket_id"], r["tags"], r["notes"]))

    section("4. add_messages：消息合账 reducer")
    mm = run_messages(mini, mini_messages)
    kv("mini", mm)
    if real_available():
        from langchain_core import messages as real_messages
        rm = run_messages(real_ns(), real_messages)
        kv("real", rm)
        kv("same", mm == rm)


if __name__ == "__main__":
    main()
