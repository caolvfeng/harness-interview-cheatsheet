# -*- coding: utf-8 -*-
r"""demo_18_supervisor_multiagent.py —— 第 18 章 多代理：Supervisor 用 Command.goto 在检索/核算两个 worker 间调度。

Supervisor 节点按轮次用 Command(goto=worker, update={...}) 派单，worker 完成后回到
Supervisor；两轮调度收口到 END。messages 通道用 add_messages reducer 记录每次交接。
另演示「Command.goto 指向不存在节点」的失败路径。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_18
"""
import warnings
warnings.filterwarnings("ignore")
import logging

logging.getLogger("langgraph").setLevel(logging.CRITICAL)
import operator
from typing import Annotated, TypedDict

from _support import kv, real_available, real_ns, retrieve, section


def _build(mod, messages_mod):
    class CostState(TypedDict):
        query: str
        round: int
        next_worker: str
        log: Annotated[list, operator.add]
        messages: Annotated[list, mod.add_messages]

    def supervisor(state: dict) -> "mod.Command":
        r = state.get("round", 0)
        if r >= 2:
            return mod.Command(goto=mod.END, update={"log": [f"supervisor: 已完成 {r} 轮调度，收口"]})
        nxt = "worker_a" if r == 0 else "worker_b"
        return mod.Command(
            goto=nxt,
            update={"round": r + 1, "next_worker": nxt,
                    "log": [f"supervisor: 第 {r + 1} 轮派给 {nxt}"]},
        )

    def worker_a(state: dict) -> dict:
        docs = retrieve(state["query"], k=1)
        head = docs[0]["text"][:18] if docs else "无命中"
        note = f"worker_a: 检索到 {docs[0]['key'] if docs else '无'}：{head}"
        return {"log": [note], "messages": [messages_mod.AIMessage(content=note)]}

    def worker_b(state: dict) -> dict:
        note = "worker_b: 核算线束单价区间，复核报价良率假设与年降条款"
        return {"log": [note], "messages": [messages_mod.AIMessage(content=note)]}

    g = mod.StateGraph(CostState)
    g.add_node("supervisor", supervisor)
    g.add_node("worker_a", worker_a)
    g.add_node("worker_b", worker_b)
    g.add_edge(mod.START, "supervisor")
    g.add_edge("worker_a", "supervisor")
    g.add_edge("worker_b", "supervisor")
    return g.compile()


def _run(mod, messages_mod, query: str) -> dict:
    graph = _build(mod, messages_mod)
    return graph.invoke({
        "query": query, "round": 0, "next_worker": "", "log": [], "messages": [],
    })


def _invalid_goto(mod) -> str:
    class Bad(TypedDict):
        log: Annotated[list, operator.add]

    def ghost_supervisor(state: dict) -> "mod.Command":
        return mod.Command(goto="ghost_worker", update={"log": ["派单到不存在的节点"]})

    g = mod.StateGraph(Bad)
    g.add_node("supervisor", ghost_supervisor)
    g.add_edge(mod.START, "supervisor")
    try:
        g.compile().invoke({"log": []})
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc).splitlines()[0][:110]}"


def main() -> None:
    import mini_langgraph as mini
    from mini_langgraph import messages as mini_messages

    section("1. Supervisor 两轮调度轨迹（mini）")
    mini_out = _run(mini, mini_messages, "线束 铜价")
    kv("mini log", mini_out["log"])
    kv("mini messages", [m.type for m in mini_out["messages"]])

    section("2. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            from langchain_core import messages as real_messages
            real_out = _run(mod, real_messages, "线束 铜价")
            kv("real log", real_out["log"])
            kv("real messages", [m.type for m in real_out["messages"]])
            kv("same", mini_out["log"] == real_out["log"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")

    section("3. 失败路径：Command.goto 指向不存在的节点")
    kv("mini", _invalid_goto(mini))
    if real_available():
        mod = real_ns()
        try:
            kv("real", _invalid_goto(mod))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")


if __name__ == "__main__":
    main()
