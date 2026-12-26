# -*- coding: utf-8 -*-
r"""demo_29_failure_review.py —— 第 29 章 失败复盘：reducer 冲突、循环不收敛、checkpoint 膨胀、interrupt 丢状态四类故障，各复现现象并给出修复后结果。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_29
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


def _probe(fn) -> str:
    try:
        fn()
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}"


# ───────────────────────────── 故障①：reducer 冲突 ─────────────────────────────

def conflict_before(mod) -> str:
    class Bad(TypedDict):
        x: int

    g = mod.StateGraph(Bad)
    g.add_node("n1", lambda _s: {"x": 1})
    g.add_node("n2", lambda _s: {"x": 2})
    g.add_edge(mod.START, "n1")
    g.add_edge(mod.START, "n2")
    g.add_edge("n1", mod.END)
    g.add_edge("n2", mod.END)
    return _probe(lambda: g.compile().invoke({"x": 0}))


def conflict_after(mod) -> dict:
    class Fixed(TypedDict):
        tags: Annotated[list, operator.add]

    g = mod.StateGraph(Fixed)
    g.add_node("n1", lambda _s: {"tags": ["线束"]})
    g.add_node("n2", lambda _s: {"tags": ["铜价"]})
    g.add_edge(mod.START, "n1")
    g.add_edge(mod.START, "n2")
    g.add_edge("n1", mod.END)
    g.add_edge("n2", mod.END)
    return g.compile().invoke({"tags": []})


# ───────────────────────────── 故障②：循环不收敛 ─────────────────────────────

def loop_before(mod) -> str:
    class R(TypedDict):
        x: int

    g = mod.StateGraph(R)
    g.add_node("a", lambda s: {"x": s["x"] + 1})
    g.add_edge(mod.START, "a")
    g.add_edge("a", "a")
    return _probe(lambda: g.compile().invoke({"x": 0}, {"recursion_limit": 5}))


def loop_after(mod) -> dict:
    class R2(TypedDict):
        x: int
        steps: Annotated[list, operator.add]

    def a(s: dict) -> dict:
        return {"x": s["x"] + 1, "steps": [f"s{s['x']}"]}

    def router(s: dict) -> str:
        return "a" if len(s["steps"]) < 2 else mod.END

    g = mod.StateGraph(R2)
    g.add_node("a", a)
    g.add_edge(mod.START, "a")
    g.add_conditional_edges("a", router, {"a": "a", mod.END: mod.END})
    return g.compile().invoke({"x": 0, "steps": []})


# ───────────────────────────── 故障③：checkpoint 膨胀 ─────────────────────────────

def _build_cp_graph(mod):
    class Cp(TypedDict):
        step: int
        note: str

    def n(s: dict) -> dict:
        return {"note": f"step-{s['step']}"}

    g = mod.StateGraph(Cp)
    g.add_node("n", n)
    g.add_edge(mod.START, "n")
    g.add_edge("n", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def bloat_ledger(compiled, thread_id: str, invokes: int) -> dict:
    cfg = {"configurable": {"thread_id": thread_id}}
    for i in range(invokes):
        compiled.invoke({"step": i, "note": ""}, cfg)
    tups = list(compiled.checkpointer.list(cfg))
    latest = compiled.get_state(cfg)
    return {
        "checkpoints": len(tups),
        "state_keys": len(latest.values),
        "state_size_chars": len(dumps(latest.values)),
    }


# ───────────────────────────── 故障④：interrupt 丢状态 ─────────────────────────────

def _build_interrupt_graph(mod, with_saver: bool):
    class I(TypedDict):
        amount: float
        decision: str

    def review(s: dict) -> dict:
        rv = mod.interrupt({"action": "approve", "amount": s["amount"]})
        return {"decision": f"review:{rv}"}

    g = mod.StateGraph(I)
    g.add_node("review", review)
    g.add_edge(mod.START, "review")
    g.add_edge("review", mod.END)
    saver = mod.InMemorySaver() if with_saver else None
    return g.compile(checkpointer=saver)


def lost_state_before(mod) -> dict:
    compiled = _build_interrupt_graph(mod, with_saver=False)
    cfg = {"configurable": {"thread_id": "lost-1"}}
    first = compiled.invoke({"amount": 1.0, "decision": ""}, cfg)
    resumed = _probe(lambda: compiled.invoke(mod.Command(resume="yes"), cfg))
    fresh_none = _probe(lambda: compiled.invoke(None, {"configurable": {"thread_id": "lost-2"}}))
    return {
        "first_interrupt": "__interrupt__" in first,
        "resume_without_saver": resumed,
        "invoke_none_fresh": fresh_none,
    }


def lost_state_after(mod) -> dict:
    compiled = _build_interrupt_graph(mod, with_saver=True)
    cfg = {"configurable": {"thread_id": "kept-1"}}
    compiled.invoke({"amount": 1.0, "decision": ""}, cfg)
    out = compiled.invoke(mod.Command(resume="yes"), cfg)
    return {"status": "done", "decision": out.get("decision")}


def main() -> None:
    section("1. 故障①：两个并行节点写同一个 LastValue 字段")
    kv("mini 现象", conflict_before(mini))
    kv("mini 根因", "LastValue 通道同一步只收一个值，并发写第二次触发 InvalidUpdateError")
    fixed = conflict_after(mini)
    kv("mini 修复后(reducer 追加)", dumps(fixed))

    section("2. 故障②：a→a 自循环超过 recursion_limit 不收敛")
    kv("mini 现象", loop_before(mini))
    kv("mini 根因", "缺少终止条件，超递归上限仍未命中 END")
    loop_fixed = loop_after(mini)
    kv("mini 修复后(计数+条件边终止)", dumps(loop_fixed))

    section("3. 故障③：同一 thread 连续 6 次 invoke 的 checkpoint 膨胀")
    bloated = bloat_ledger(_build_cp_graph(mini), "bloated", 6)
    kv("mini 膨胀线程", dumps(bloated))
    fresh = bloat_ledger(_build_cp_graph(mini), "fresh", 1)
    kv("mini 新线程对照", dumps(fresh))
    kv("mini 裁剪建议", "长会话换 thread_id；定期 prune 旧 checkpoint；只保留最近 N 个；大对象不要进 state")

    section("4. 故障④：无 checkpointer 的图 interrupt 后无法恢复")
    before = lost_state_before(mini)
    kv("mini 现象", dumps(before))
    kv("mini 根因", "未挂 checkpointer，挂起状态未落盘，resume 找不到上下文；全新线程收到 None 输入也无快照可恢复")
    after = lost_state_after(mini)
    kv("mini 修复后(挂 checkpointer + 同一 thread_id)", dumps(after))

    section("5. 真实 langgraph 对照（异常类型与修复结果对齐）")
    if real_available():
        try:
            r_ns = real_ns()
            kv("real 冲突现象", conflict_before(r_ns))
            kv("real 修复后", dumps(conflict_after(r_ns)))
            kv("real 循环现象", loop_before(r_ns))
            kv("real 修复后", dumps(loop_after(r_ns)))
            r_bloat = bloat_ledger(_build_cp_graph(r_ns), "r-bloated", 6)
            kv("real 膨胀线程", dumps(r_bloat))
            r_fresh = bloat_ledger(_build_cp_graph(r_ns), "r-fresh", 1)
            kv("real 新线程对照", dumps(r_fresh))
            kv("real 丢状态现象", dumps(lost_state_before(r_ns)))
            kv("real 修复后", dumps(lost_state_after(r_ns)))

            kv("same 冲突修复", conflict_after(r_ns) == fixed)
            kv("same 循环修复", loop_after(r_ns) == loop_fixed)
            kv("same 膨胀 state 大小", r_bloat["state_size_chars"] == bloated["state_size_chars"])
            kv("same 修复后决策", lost_state_after(r_ns)["decision"] == after["decision"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    else:
        kv("real", "不可用（请在 .venv 下运行）")


if __name__ == "__main__":
    main()
