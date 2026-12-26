# -*- coding: utf-8 -*-
r"""demo_05_subgraph.py —— 第 5 章 子图：编译后的子图作为父图节点，同名 key 透传/合并，子图内部条件边。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_05
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class SubState(TypedDict):
    """子图只认识 n、level、sub_out 三个字段。"""
    n: int
    level: str
    sub_out: Annotated[list, operator.add]


class ParentState(TypedDict):
    """父图多一个 department 字段，子图看不到、也不会回写它。"""
    n: int
    level: str
    department: str
    sub_out: Annotated[list, operator.add]


def _build_sub(mod):
    def prepare(s):
        return {"sub_out": [f"prepare n={s['n']}"]}

    def branch(s):
        return s["level"]

    def estimate(_s):
        return {"sub_out": ["estimate 核算"]}

    def review(_s):
        return {"sub_out": ["review 复核"]}

    def final(s):
        return {"sub_out": [f"final n={s['n']}"]}

    g = mod.StateGraph(SubState)
    g.add_node("prepare", prepare)
    g.add_node("estimate", estimate)
    g.add_node("review", review)
    g.add_node("final", final)
    g.add_edge(mod.START, "prepare")
    g.add_conditional_edges("prepare", branch, {"high": "estimate", "low": "review"})
    g.add_edge("estimate", "final")
    g.add_edge("review", "final")
    g.add_edge("final", mod.END)
    return g.compile()


def _build_parent(mod):
    sub = _build_sub(mod)

    def lead(s):
        return {"n": s["n"] + 1}

    g = mod.StateGraph(ParentState)
    g.add_node("lead", lead)
    g.add_node("sub", sub)
    g.add_edge(mod.START, "lead")
    g.add_edge("lead", "sub")
    g.add_edge("sub", mod.END)
    return g.compile()


def main() -> None:
    section("1. 父图 lead -> 子图 sub（子图内部 prepare -> 条件分支 -> final）")
    payload = {"n": 1, "level": "high", "department": "成本工程部", "sub_out": []}
    m = _build_parent(mini).invoke(payload)
    kv("mini", dumps(m))
    if real_available():
        try:
            r = _build_parent(real_ns()).invoke(payload)
            kv("real", dumps(r))
            kv("same", r == m)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("2. 低档位分支：level=low 走 review 路径")
    m_low = _build_parent(mini).invoke({"n": 2, "level": "low", "department": "采购", "sub_out": []})
    kv("mini", dumps(m_low))
    if real_available():
        try:
            r_low = _build_parent(real_ns()).invoke({"n": 2, "level": "low", "department": "采购", "sub_out": []})
            kv("real", dumps(r_low))
            kv("same", r_low == m_low)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. 边界：子图未知字段 department 原样保留，不进入子图 schema")
    kv("mini department", m["department"])
    kv("mini sub_out 调用轨迹", dumps(m["sub_out"]))
    if real_available():
        try:
            kv("real department", m and _build_parent(real_ns()).invoke(payload)["department"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 已知 mini/real 差异提示")
    kv("mini 子图", "编译图作为节点调用时不共享父图 checkpointer、不写 namespace（见 mini_deltas）")
    kv("real 子图", "真实侧子图通过共享 channel 与 namespace 与父图对接")


if __name__ == "__main__":
    main()
