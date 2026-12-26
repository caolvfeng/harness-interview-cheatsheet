# -*- coding: utf-8 -*-
r"""demo_07_time_travel.py —— 第 7 章 状态历史与回溯：get_state_history 遍历、旧检查点重放、update_state 分叉续跑。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_07
"""
from typing import TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class TtState(TypedDict):
    x: int


def _build(mod):
    def a(_s): return {"x": 1}
    def b(s): return {"x": s["x"] + 10}
    def c(s): return {"x": s["x"] + 100}

    g = mod.StateGraph(TtState)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_node("c", c)
    g.add_edge(mod.START, "a")
    g.add_edge("a", "b")
    g.add_edge("b", "c")
    g.add_edge("c", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def _summarize(snap) -> dict:
    return {
        "step": snap.metadata.get("step"),
        "source": snap.metadata.get("source"),
        "next": list(snap.next),
        "values": snap.values,
    }


def _history(comp, cfg) -> list:
    return [_summarize(s) for s in comp.get_state_history(cfg)]


def main() -> None:
    section("1. 三步图 a -> b -> c：遍历 get_state_history（新到旧）")
    mc = _build(mini)
    cfg = {"configurable": {"thread_id": "tt1"}}
    mc.invoke({"x": 0}, cfg)
    mh = _history(mc, cfg)
    kv("mini 历史条数", len(mh))
    kv("mini 历史", dumps(mh))
    if real_available():
        try:
            rc = _build(real_ns())
            rcfg = {"configurable": {"thread_id": "tt1"}}
            rc.invoke({"x": 0}, rcfg)
            rh = _history(rc, rcfg)
            kv("real 历史条数", len(rh))
            kv("real 历史", dumps(rh))
            m_loop = [h for h in mh if h["source"] == "loop" and h["values"].get("x", 0) != 0]
            r_loop = [h for h in rh if h["source"] == "loop" and h["values"].get("x", 0) != 0]
            kv("终态相同", mh[0]["values"] == rh[0]["values"])
            kv("loop 链 values 对齐", [h["values"] for h in r_loop] == [h["values"] for h in m_loop])
            kv("loop 链 next 对齐", [h["next"] for h in r_loop] == [h["next"] for h in m_loop])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("2. 取历史检查点重放：invoke(None, old_config) 从该状态继续跑完")
    old = list(mc.get_state_history(cfg))[-2]
    m_replay = mc.invoke(None, old.config)
    kv("mini 重放结果", dumps(m_replay))
    if real_available():
        try:
            r_old = list(rc.get_state_history(rcfg))[-2]
            r_replay = rc.invoke(None, r_old.config)
            kv("real 重放结果", dumps(r_replay))
            kv("same", r_replay == m_replay)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. update_state 分叉：把 x 改成 5，as_node='a'，按 a 的出边重算 next")
    fork_cfg = mc.update_state(cfg, {"x": 5}, as_node="a")
    m_st = mc.get_state(fork_cfg)
    kv("mini 分叉后 values", dumps(m_st.values))
    kv("mini 分叉后 next", dumps(m_st.next))
    m_cont = mc.invoke(None, fork_cfg)
    kv("mini 分叉续跑", dumps(m_cont))
    if real_available():
        try:
            r_fork = rc.update_state(rcfg, {"x": 5}, as_node="a")
            r_st = rc.get_state(r_fork)
            kv("real 分叉后 values", dumps(r_st.values))
            kv("real 分叉后 next", dumps(r_st.next))
            r_cont = rc.invoke(None, r_fork)
            kv("real 分叉续跑", dumps(r_cont))
            kv("same", r_cont == m_cont)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
