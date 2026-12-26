# -*- coding: utf-8 -*-
r"""demo_01_state_channels.py —— 第 1 章 State 与 Channel：TypedDict schema、LastValue 冲突、reducer 折叠与未知字段忽略。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_01
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


# ───────────────────────────── 状态 schema（模块顶层定义，禁止 future annotations） ─────────────────────────────

class CostState(TypedDict):
    """普通 LastValue 字段 ticket；两个 reducer 字段：tags 用 operator.add，notes 用自定义拼接。"""
    ticket: str
    tags: Annotated[list, operator.add]
    notes: Annotated[list, lambda a, b: a + b]


class ConflictState(TypedDict):
    """两个并行节点在同一超步写同一个 LastValue 字段 x，必须抛 InvalidUpdateError。"""
    x: int


class SeqState(TypedDict):
    """price 是 LastValue（后写覆盖）；history 是 BinaryOperatorAggregate（追加）。"""
    price: int
    history: Annotated[list, operator.add]


class ExtraKeyState(TypedDict):
    """节点返回 schema 里没有的字段时，该字段被静默忽略。"""
    x: int


def _run_conflict(mod) -> str:
    def n1(_s):
        return {"x": 1}

    def n2(_s):
        return {"x": 2}

    g = mod.StateGraph(ConflictState)
    g.add_node("n1", n1)
    g.add_node("n2", n2)
    g.add_edge(mod.START, "n1")
    g.add_edge(mod.START, "n2")
    g.add_edge("n1", mod.END)
    g.add_edge("n2", mod.END)
    try:
        g.compile().invoke({"x": 0})
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}"


def _run_parallel(mod) -> dict:
    def a(_s):
        return {"tags": ["线束"], "notes": ["A: 核价"]}

    def b(_s):
        return {"tags": ["铜价"], "notes": ["B: 调价条款"]}

    g = mod.StateGraph(CostState)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_edge(mod.START, "a")
    g.add_edge(mod.START, "b")
    g.add_edge("a", mod.END)
    g.add_edge("b", mod.END)
    return g.compile().invoke({"ticket": "T-2026-001", "tags": [], "notes": []})


def _run_sequence(mod) -> dict:
    def a1(_s):
        return {"price": 100, "history": ["报价 100"]}

    def b1(s):
        return {"price": 120, "history": [f"复核 120（上一轮 {s['price']}）"]}

    g = mod.StateGraph(SeqState)
    g.add_node("a1", a1)
    g.add_node("b1", b1)
    g.add_edge(mod.START, "a1")
    g.add_edge("a1", "b1")
    g.add_edge("b1", mod.END)
    return g.compile().invoke({"price": 0, "history": []})


def _run_extra_key(mod) -> dict:
    def node(_s):
        return {"x": 7, "dropped_field": "不会进入状态"}

    g = mod.StateGraph(ExtraKeyState)
    g.add_node("node", node)
    g.add_edge(mod.START, "node")
    g.add_edge("node", mod.END)
    return g.compile().invoke({})


def main() -> None:
    section("1. schema → 通道类型识别（mini channels_from_schema）")
    specs = mini.channels_from_schema(CostState)
    kv("schema keys", ["ticket", "tags", "notes"])
    kv("reducer 字段", [k for k, v in specs.items() if v().__class__.__name__ == "BinaryOperatorAggregate"])
    kv("LastValue 字段", [k for k, v in specs.items() if v().__class__.__name__ == "LastValue"])

    section("2. LastValue 同超步写两次 → InvalidUpdateError")
    kv("mini", _run_conflict(mini))
    if real_available():
        try:
            kv("real", _run_conflict(real_ns()))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. reducer 字段并行写：operator.add / 自定义 lambda 折叠")
    m = _run_parallel(mini)
    kv("mini", {"ticket": m["ticket"], "tags": m["tags"], "notes": m["notes"]})
    if real_available():
        try:
            r = _run_parallel(real_ns())
            kv("real", {"ticket": r["ticket"], "tags": r["tags"], "notes": r["notes"]})
            kv("same", (m["ticket"], m["tags"], m["notes"]) == (r["ticket"], r["tags"], r["notes"]))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 自定义 reducer：列表拼接，首值不取 reducer（首值语义）")
    kv("mini", {"notes": m["notes"]})

    section("5. LastValue 覆盖 vs BinaryOperatorAggregate 追加（同一条顺序链）")
    s = _run_sequence(mini)
    kv("mini", {"price": s["price"], "history": s["history"]})
    if real_available():
        try:
            rr = _run_sequence(real_ns())
            kv("real", {"price": rr["price"], "history": rr["history"]})
            kv("same", (rr["price"], rr["history"]) == (s["price"], s["history"]))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("6. 边界：未知 update key 被忽略；缺输入 key 不报错")
    e = _run_extra_key(mini)
    kv("mini", dumps(e))
    if real_available():
        try:
            er = _run_extra_key(real_ns())
            kv("real", dumps(er))
            kv("same", er == e)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
