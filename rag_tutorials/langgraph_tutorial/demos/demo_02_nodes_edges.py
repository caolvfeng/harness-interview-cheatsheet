# -*- coding: utf-8 -*-
r"""demo_02_nodes_edges.py —— 第 2 章 节点与边：线性边、条件边与 path_map、add_sequence、汇合 join、图视图。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_02
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class LinearState(TypedDict):
    x: int


class CondState(TypedDict):
    route: str


class SeqState(TypedDict):
    steps: Annotated[list, operator.add]


class JoinState(TypedDict):
    arrived: Annotated[list, operator.add]


# ───────────────────────────── 各图构造器（mod = mini 或 real_ns()） ─────────────────────────────

def build_linear(mod):
    def a(_s): return {"x": 1}
    def b(s): return {"x": s["x"] + 1}
    g = mod.StateGraph(LinearState)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_edge(mod.START, "a")
    g.add_edge("a", "b")
    g.add_edge("b", mod.END)
    return g.compile()


def build_conditional(mod, use_map: bool):
    def router(s):
        key = "high" if s["route"] == "high" else "low"
        if use_map:
            return key
        return "approve" if key == "high" else "hold"

    def approve(_s): return {"route": "approve"}
    def hold(_s): return {"route": "hold"}

    g = mod.StateGraph(CondState)
    g.add_node("approve", approve)
    g.add_node("hold", hold)
    if use_map:
        g.add_conditional_edges(mod.START, router, {"high": "approve", "low": "hold"})
    else:
        g.add_conditional_edges(mod.START, router)
    g.add_edge("approve", mod.END)
    g.add_edge("hold", mod.END)
    return g.compile()


def build_sequence(mod):
    def check(_s): return {"steps": ["核料号"]}
    def quote(_s): return {"steps": ["比报价"]}
    def report(_s): return {"steps": ["出 BOM 成本"]}
    g = mod.StateGraph(SeqState)
    g.add_sequence([("check", check), ("quote", quote), ("report", report)])
    g.add_edge(mod.START, "check")
    g.add_edge("report", mod.END)
    return g.compile()


def build_join(mod):
    def a(_s): return {"arrived": ["线束"]}
    def b(_s): return {"arrived": ["连接器"]}
    def c(s): return {"arrived": [f"合并 {len(s['arrived'])} 路"]}
    g = mod.StateGraph(JoinState)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_node("c", c)
    g.add_edge(mod.START, "a")
    g.add_edge(mod.START, "b")
    g.add_edge(["a", "b"], "c")
    g.add_edge("c", mod.END)
    return g.compile()


def build_entry_finish(mod):
    def in_node(_s): return {"x": 1}
    def out_node(s): return {"x": s["x"] + 1}
    g = mod.StateGraph(LinearState)
    g.add_node("in", in_node)
    g.add_node("out", out_node)
    g.set_entry_point("in")
    g.add_edge("in", "out")
    g.set_finish_point("out")
    return g.compile()


def _view(graph) -> dict:
    gv = graph.get_graph()
    if isinstance(gv.nodes, dict):
        nodes = sorted(gv.nodes.keys())
        edges = sorted((e.source, e.target) for e in gv.edges)
    else:
        nodes = sorted(gv.nodes)
        edges = sorted(gv.edges)
    return {"nodes": nodes, "edges": edges}


def _bad_edge(mod) -> str:
    g = mod.StateGraph(LinearState)
    g.add_node("ok", lambda _s: {"x": 1})
    try:
        g.add_edge(mod.START, "ok")
        g.add_edge("ok", "missing_node")
        g.compile()
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}"


def main() -> None:
    section("1. 线性边：START -> a -> b -> END")
    m = build_linear(mini).invoke({"x": 0})
    kv("mini", dumps(m))
    if real_available():
        try:
            r = build_linear(real_ns()).invoke({"x": 0})
            kv("real", dumps(r))
            kv("same", r == m)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("2. 条件边：path 直接返回节点名 / path_map 映射")
    c1 = build_conditional(mini, use_map=False).invoke({"route": "high"})
    kv("mini 直接命名", dumps(c1))
    c2 = build_conditional(mini, use_map=True).invoke({"route": "low"})
    kv("mini path_map", dumps(c2))
    if real_available():
        try:
            r1 = build_conditional(real_ns(), use_map=False).invoke({"route": "high"})
            r2 = build_conditional(real_ns(), use_map=True).invoke({"route": "low"})
            kv("real 直接命名", dumps(r1))
            kv("real path_map", dumps(r2))
            kv("same", r1 == c1 and r2 == c2)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. add_sequence：依次链接 check -> quote -> report")
    s = build_sequence(mini).invoke({"steps": []})
    kv("mini", dumps(s))
    if real_available():
        try:
            rr = build_sequence(real_ns()).invoke({"steps": []})
            kv("real", dumps(rr))
            kv("same", rr == s)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 汇合 join：a、b 都完成后才触发 c")
    j = build_join(mini).invoke({"arrived": []})
    kv("mini", dumps(j))
    if real_available():
        try:
            rj = build_join(real_ns()).invoke({"arrived": []})
            kv("real", dumps(rj))
            kv("same", rj == j)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("5. set_entry_point / set_finish_point 与图视图")
    ep = build_entry_finish(mini)
    kv("mini view", dumps(_view(ep)))
    if real_available():
        try:
            rv = build_entry_finish(real_ns())
            kv("real view", dumps(_view(rv)))
            kv("nodes same", _view(rv)["nodes"] == _view(ep)["nodes"])
            kv("edges same", _view(rv)["edges"] == _view(ep)["edges"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("6. 图的 ASCII / Mermaid 文本")
    gv = ep.get_graph()
    kv("mini mermaid", dumps(gv.draw_mermaid().splitlines()))
    try:
        kv("mini ascii", dumps(gv.draw_ascii().splitlines()))
    except Exception as exc:  # noqa: BLE001
        kv("mini ascii", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    if real_available():
        try:
            rgv = build_entry_finish(real_ns()).get_graph()
            kv("real mermaid nodes", dumps(sorted(rgv.nodes.keys())))
            try:
                kv("real ascii", dumps(rgv.draw_ascii().splitlines()))
            except Exception as exc2:  # noqa: BLE001
                kv("real ascii", f"{type(exc2).__name__}: {str(exc2).splitlines()[0][:100]}")
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("7. 边界：边指向不存在的节点 → ValueError")
    kv("mini", _bad_edge(mini))
    if real_available():
        try:
            kv("real", _bad_edge(real_ns()))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
