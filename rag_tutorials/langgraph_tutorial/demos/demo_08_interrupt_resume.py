# -*- coding: utf-8 -*-
r"""demo_08_interrupt_resume.py —— 第 8 章 Interrupt：人工审批挂起、Command(resume) 恢复、拒绝分支、重跑挂起与静态断点。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_08
"""
import re
from typing import TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini

_HEX32 = re.compile(r"[0-9a-f]{32}")


class ApproveState(TypedDict):
    amount: float
    decision: str


def _build(mod):
    def review(state):
        dec = mod.interrupt({"action": "approve", "amount": state["amount"]})
        return {"decision": "approved" if dec.get("approved") else "rejected"}

    def done(state):
        return {"decision": state["decision"] + "-done"}

    g = mod.StateGraph(ApproveState)
    g.add_node("review", review)
    g.add_node("done", done)
    g.add_edge(mod.START, "review")
    g.add_edge("review", "done")
    g.add_edge("done", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def _id_mark(interrupt_obj) -> dict:
    iid = getattr(interrupt_obj, "id", "")
    return {"value": interrupt_obj.value, "id_is_hex32": bool(iid and _HEX32.fullmatch(str(iid)))}


def _build_static(mod):
    class B(TypedDict):
        x: int

    def a(_s): return {"x": 1}
    def b(s): return {"x": s["x"] + 10}

    g = mod.StateGraph(B)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_edge(mod.START, "a")
    g.add_edge("a", "b")
    g.add_edge("b", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver(), interrupt_before=["b"])


def main() -> None:
    section("1. 人工审批中断：首跑返回 __interrupt__，get_state 记录 next 与 interrupts")
    mc = _build(mini)
    cfg = {"configurable": {"thread_id": "h1"}}
    r1 = mc.invoke({"amount": 12000.0, "decision": ""}, cfg)
    m_it = r1["__interrupt__"][0]
    kv("mini interrupt", dumps(_id_mark(m_it)))
    m_st = mc.get_state(cfg)
    kv("mini next", dumps(m_st.next))
    kv("mini interrupts", len(m_st.interrupts))
    if real_available():
        try:
            rc = _build(real_ns())
            rcfg = {"configurable": {"thread_id": "h1"}}
            rr1 = rc.invoke({"amount": 12000.0, "decision": ""}, rcfg)
            r_it = rr1["__interrupt__"][0]
            kv("real interrupt", dumps(_id_mark(r_it)))
            r_st = rc.get_state(rcfg)
            kv("real next", dumps(r_st.next))
            kv("real interrupts", len(r_st.interrupts))
            kv("value same", r_it.value == m_it.value)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    RealCommand = real_ns().Command if real_available() else None

    section("2. Command(resume={'approved': True}) 恢复，继续跑到 done")
    m2 = mc.invoke(mini.Command(resume={"approved": True}), cfg)
    kv("mini", dumps(m2))
    if real_available():
        try:
            r2 = rc.invoke(RealCommand(resume={"approved": True}), rcfg)
            kv("real", dumps(r2))
            kv("same", r2 == m2)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("3. 拒绝分支：resume approved=False")
    mc_rej = _build(mini)
    cfg_rej = {"configurable": {"thread_id": "h2"}}
    mc_rej.invoke({"amount": 300.0, "decision": ""}, cfg_rej)
    m_rej = mc_rej.invoke(mini.Command(resume={"approved": False}), cfg_rej)
    kv("mini", dumps(m_rej))
    if real_available():
        try:
            rc_rej = _build(real_ns())
            rcfg_rej = {"configurable": {"thread_id": "h2"}}
            rc_rej.invoke({"amount": 300.0, "decision": ""}, rcfg_rej)
            r_rej = rc_rej.invoke(RealCommand(resume={"approved": False}), rcfg_rej)
            kv("real", dumps(r_rej))
            kv("same", r_rej == m_rej)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 挂起态 invoke(None, cfg) 重跑仍然挂起")
    mc_p = _build(mini)
    cfg_p = {"configurable": {"thread_id": "h3"}}
    mc_p.invoke({"amount": 12.0, "decision": ""}, cfg_p)
    m_pending = mc_p.invoke(None, cfg_p)
    kv("mini 仍挂起", "__interrupt__" in m_pending)
    if real_available():
        try:
            rc_p = _build(real_ns())
            rcfg_p = {"configurable": {"thread_id": "h3"}}
            rc_p.invoke({"amount": 12.0, "decision": ""}, rcfg_p)
            r_pending = rc_p.invoke(None, rcfg_p)
            kv("real 仍挂起", "__interrupt__" in r_pending)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("5. 边界：缺 thread_id 报错；全新线程 invoke(None) 无输入")
    try:
        mc.invoke(None)
        kv("mini 无 config", "未报错")
    except Exception as exc:  # noqa: BLE001
        kv("mini 无 config", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    try:
        mc.invoke(None, {"configurable": {"thread_id": "h9"}})
        kv("mini 新线程", "未报错")
    except Exception as exc:  # noqa: BLE001
        kv("mini 新线程", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    if real_available():
        try:
            rc.invoke(None)
            kv("real 无 config", "未报错")
        except Exception as exc:  # noqa: BLE001
            kv("real 无 config", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
        try:
            rc.invoke(None, {"configurable": {"thread_id": "h9"}})
            kv("real 新线程", "未报错")
        except Exception as exc:  # noqa: BLE001
            kv("real 新线程", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("6. 静态断点：compile(interrupt_before=['b'])，get_state next 与续跑")
    ms = _build_static(mini)
    scfg = {"configurable": {"thread_id": "s1"}}
    ms.invoke({"x": 0}, scfg)
    m_st = ms.get_state(scfg)
    kv("mini next", dumps(m_st.next))
    m_cont = ms.invoke(None, scfg)
    kv("mini 续跑", dumps(m_cont))
    if real_available():
        try:
            rs = _build_static(real_ns())
            rscfg = {"configurable": {"thread_id": "s1"}}
            rs.invoke({"x": 0}, rscfg)
            r_st = rs.get_state(rscfg)
            kv("real next", dumps(r_st.next))
            r_cont = rs.invoke(None, rscfg)
            kv("real 续跑", dumps(r_cont))
            kv("next same", r_st.next == m_st.next)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    kv("mini 已知限制", "mini 静态断点续跑：invoke(None) 会再次挂起（见最终回报 mini bug 清单）")


if __name__ == "__main__":
    main()
