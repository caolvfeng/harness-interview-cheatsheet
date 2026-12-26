# -*- coding: utf-8 -*-
r"""demo_06_checkpointer.py —— 第 6 章 Checkpointer：同线程累积、线程隔离、get_state 快照、存储语义统计、无检查点不累积。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_06
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class CheckState(TypedDict):
    ticket: str
    log: Annotated[list, operator.add]


def _build(mod, with_saver: bool):
    def node(s):
        return {"log": [f"visit ticket={s['ticket']}"]}

    g = mod.StateGraph(CheckState)
    g.add_node("node", node)
    g.add_edge(mod.START, "node")
    g.add_edge("node", mod.END)
    saver = mod.InMemorySaver() if with_saver else None
    return g.compile(checkpointer=saver), saver


def _saver_stats(saver) -> dict:
    storage = saver.storage
    if not storage:
        return {"threads": 0, "checkpoints": 0}
    first = next(iter(storage.values()))
    if not isinstance(first, dict):
        return {"threads": 0, "checkpoints": 0}
    ns_bucket = next(iter(first.values())) if isinstance(first, dict) else {}
    leaf = next(iter(ns_bucket.values())) if isinstance(ns_bucket, dict) else None
    if isinstance(leaf, tuple):
        # real: storage[thread_id][checkpoint_ns][checkpoint_id] = (cp, metadata, parent)
        threads = len(storage)
        checkpoints = sum(len(ns_b) for thread_bucket in storage.values() for ns_b in thread_bucket.values())
    else:
        # mini: storage[(thread_id, ns)][checkpoint_id] = {"checkpoint": ..., ...}
        threads = len(storage)
        checkpoints = sum(len(bucket) for bucket in storage.values())
    return {"threads": threads, "checkpoints": checkpoints}


def main() -> None:
    section("1. 同一 thread_id 两次 invoke：reducer 字段累积")
    mc, m_saver = _build(mini, with_saver=True)
    cfg1 = {"configurable": {"thread_id": "t1"}}
    mc.invoke({"ticket": "T1", "log": []}, cfg1)
    m2 = mc.invoke({"ticket": "T1", "log": []}, cfg1)
    kv("mini", dumps(m2))
    if real_available():
        try:
            rc, r_saver = _build(real_ns(), with_saver=True)
            rcfg1 = {"configurable": {"thread_id": "t1"}}
            rc.invoke({"ticket": "T1", "log": []}, rcfg1)
            r2 = rc.invoke({"ticket": "T1", "log": []}, rcfg1)
            kv("real", dumps(r2))
            kv("same", r2 == m2)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("2. 不同 thread_id：互不干扰")
    cfg2 = {"configurable": {"thread_id": "t2"}}
    m3 = mc.invoke({"ticket": "T2", "log": []}, cfg2)
    kv("mini t2", dumps(m3))
    if real_available():
        try:
            r3 = rc.invoke({"ticket": "T2", "log": []}, {"configurable": {"thread_id": "t2"}})
            kv("real t2", dumps(r3))
            kv("same", r3 == m3)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. get_state：values / next / metadata 摘要")
    m_st = mc.get_state(cfg1)
    kv("mini values", dumps(m_st.values))
    kv("mini next", dumps(m_st.next))
    kv("mini metadata", dumps({"source": m_st.metadata.get("source"), "step": m_st.metadata.get("step")}))
    if real_available():
        try:
            r_st = rc.get_state(rcfg1)
            kv("real values", dumps(r_st.values))
            kv("real next", dumps(r_st.next))
            kv("real metadata", dumps({"source": r_st.metadata.get("source"), "step": r_st.metadata.get("step")}))
            kv("values same", r_st.values == m_st.values)
            kv("next same", r_st.next == m_st.next)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. saver 存储语义：线程数、checkpoint 数（内部结构 mini/real 不同，只比语义）")
    kv("mini stats", dumps(_saver_stats(m_saver)))
    if real_available():
        try:
            kv("real stats", dumps(_saver_stats(r_saver)))
            tup = r_saver.get_tuple(rcfg1)
            kv("real get_tuple 字段", sorted(tup.checkpoint.keys()))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    m_tup = m_saver.get_tuple(cfg1)
    kv("mini get_tuple 字段", sorted(m_tup.checkpoint.keys()))

    section("5. 边界：不带 checkpointer，两次调用不累积")
    nc, _ = _build(mini, with_saver=False)
    nc.invoke({"ticket": "X", "log": []})
    nc2 = nc.invoke({"ticket": "X", "log": []})
    kv("mini", dumps(nc2))
    if real_available():
        try:
            rnc, _ = _build(real_ns(), with_saver=False)
            rnc.invoke({"ticket": "X", "log": []})
            rnc2 = rnc.invoke({"ticket": "X", "log": []})
            kv("real", dumps(rnc2))
            kv("same", rnc2 == nc2)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
