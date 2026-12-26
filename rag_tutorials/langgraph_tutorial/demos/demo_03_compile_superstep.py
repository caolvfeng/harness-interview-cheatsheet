# -*- coding: utf-8 -*-
r"""demo_03_compile_superstep.py —— 第 3 章 编译与超步：BSP 同超步读旧快照、values 流逐超步快照、图复用。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_03
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class BspState(TypedDict):
    """x 是 LastValue；seen 用 reducer 记录每个节点执行时读到的 x 值，用于证明 BSP 快照语义。"""
    x: int
    seen: Annotated[list, operator.add]


def _build(mod):
    def a(s):
        return {"x": 1, "seen": [f"a 读到 x={s['x']}"]}

    def b(s):
        return {"seen": [f"b 读到 x={s['x']}"]}

    def c(s):
        return {"seen": [f"c 读到 x={s['x']}"]}

    g = mod.StateGraph(BspState)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_node("c", c)
    g.add_edge(mod.START, "a")
    g.add_edge(mod.START, "b")
    g.add_edge(["a", "b"], "c")
    g.add_edge("c", mod.END)
    return g.compile()


def _run(mod, payload: dict) -> dict:
    return _build(mod).invoke(payload)


def _values(mod, payload: dict) -> list:
    return [dict(snap) for snap in _build(mod).stream(payload, stream_mode="values")]


def main() -> None:
    section("1. BSP：并行节点同超步读到旧快照，汇合节点读到合并后状态")
    payload = {"x": 0, "seen": []}
    m = _run(mini, payload)
    kv("mini", dumps(m))
    if real_available():
        try:
            r = _run(real_ns(), payload)
            kv("real", dumps(r))
            kv("same", r == m)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("2. stream_mode='values'：逐超步快照")
    mv = _values(mini, payload)
    kv("mini 快照条数", len(mv))
    kv("superstep values", dumps(mv))
    if real_available():
        try:
            rv = _values(real_ns(), payload)
            kv("real 快照条数", len(rv))
            kv("real values", dumps(rv))
            kv("same", rv == mv)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. 同一个编译产物可反复 invoke（不累积内部状态）")
    graph = _build(mini)
    twice = [graph.invoke(payload), graph.invoke(payload)]
    kv("mini 两次结果相同", twice[0] == twice[1])
    kv("mini 两次结果", dumps(twice[0]))
    if real_available():
        try:
            rgraph = _build(real_ns())
            rtwice = [rgraph.invoke(payload), rgraph.invoke(payload)]
            kv("real 两次结果相同", rtwice[0] == rtwice[1])
            kv("same", rtwice[0] == twice[0])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 边界：缺输入 key 不报错，缺失字段按通道初始态处理")

    def _run_empty(mod) -> dict:
        g = mod.StateGraph(BspState)

        def node(_s):
            return {"x": 1, "seen": ["node 不读输入"]}

        g.add_node("node", node)
        g.add_edge(mod.START, "node")
        g.add_edge("node", mod.END)
        return g.compile().invoke({})

    m_miss = None
    try:
        m_miss = _run_empty(mini)
        kv("mini", dumps(m_miss))
    except Exception as exc:  # noqa: BLE001
        kv("mini", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    if real_available():
        try:
            r_miss = _run_empty(real_ns())
            kv("real", dumps(r_miss))
            kv("same", r_miss == m_miss)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
