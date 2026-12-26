# -*- coding: utf-8 -*-
r"""demo_04_command_send.py —— 第 4 章 Command 与 Send：Command 跳转、多目标 goto、条件边 Send 扇出与非法返回。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_04
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini
from mini_langgraph.types import Send


class CmdState(TypedDict):
    route: str
    log: Annotated[list, operator.add]


class ItemsState(TypedDict):
    items: Annotated[list, operator.add]


# ───────────────────────────── A：Command(update, goto) 替代普通边 ─────────────────────────────

def _build_cmd_single(mod):
    def router(s):
        return mod.Command(update={"log": ["router"]}, goto="left")

    def left(_s): return {"log": ["left"]}
    def right(_s): return {"log": ["right"]}

    g = mod.StateGraph(CmdState)
    g.add_node("router", router)
    g.add_node("left", left)
    g.add_node("right", right)
    g.add_edge(mod.START, "router")
    g.add_edge("left", mod.END)
    g.add_edge("right", mod.END)
    return g.compile()


# ───────────────────────────── B：Command(goto=[...]) 多目标 ─────────────────────────────

def _build_cmd_multi(mod):
    def split(_s):
        return mod.Command(goto=["p1", "p2"])

    def p1(_s): return {"log": ["p1"]}
    def p2(_s): return {"log": ["p2"]}

    g = mod.StateGraph(CmdState)
    g.add_node("split", split)
    g.add_node("p1", p1)
    g.add_node("p2", p2)
    g.add_edge(mod.START, "split")
    g.add_edge("p1", mod.END)
    g.add_edge("p2", mod.END)
    return g.compile()


# ───────────────────────────── C：条件边返回 Send 列表做 map 扇出 ─────────────────────────────

def _build_send(mod):
    def fanout(_s):
        return [mod.Send("work", {"n": i}) for i in (1, 2, 3)]

    def work(state):
        return {"items": [f"v{state['n']}"]}

    g = mod.StateGraph(ItemsState)
    g.add_node("work", work)
    g.add_conditional_edges(mod.START, fanout, None)
    g.add_edge("work", mod.END)
    return g.compile()


def _send_updates(mod) -> list:
    return [dict(ev) for ev in _build_send(mod).stream({"items": []}, stream_mode="updates")]


# ───────────────────────────── D：节点直接返回 Send 列表（非法返回值） ─────────────────────────────

def _build_bad_node(mod):
    def bad(_s):
        return [Send("work", {"n": 1})]

    g = mod.StateGraph(ItemsState)
    g.add_node("bad", bad)
    g.add_edge(mod.START, "bad")
    g.add_edge("bad", mod.END)
    return g.compile()


def _run_bad(mod) -> str:
    try:
        _build_bad_node(mod).invoke({"items": []})
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}"


def main() -> None:
    section("1. Command(update, goto='left')：节点自带跳转，替代普通出边")
    m = _build_cmd_single(mini).invoke({"route": "x", "log": []})
    kv("mini", dumps(m))
    if real_available():
        try:
            r = _build_cmd_single(real_ns()).invoke({"route": "x", "log": []})
            kv("real", dumps(r))
            kv("same", r == m)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("2. Command(goto=[...])：同一节点派发两个后继并行执行")
    mm = _build_cmd_multi(mini).invoke({"route": "x", "log": []})
    kv("mini", dumps(mm))
    if real_available():
        try:
            rr = _build_cmd_multi(real_ns()).invoke({"route": "x", "log": []})
            kv("real", dumps(rr))
            kv("same", rr == mm)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. 条件边返回 Send 列表：map 扇出，reducer 汇总 items")
    ms = _build_send(mini).invoke({"items": []})
    kv("mini invoke", dumps(ms))
    mu = _send_updates(mini)
    kv("mini updates 条数", len(mu))
    kv("mini updates", dumps(mu))
    if real_available():
        try:
            rs = _build_send(real_ns()).invoke({"items": []})
            kv("real invoke", dumps(rs))
            ru = _send_updates(real_ns())
            kv("real updates 条数", len(ru))
            kv("real updates", dumps(ru))
            kv("same", rs == ms and ru == mu)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 失败路径：节点直接返回 Send 列表（Send 只能来自条件边 path）")
    kv("mini", _run_bad(mini))
    if real_available():
        try:
            kv("real", _run_bad(real_ns()))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
