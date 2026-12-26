# -*- coding: utf-8 -*-
r"""demo_26_deploy_shapes.py —— 第 26 章 部署形态：同一张审批流图模拟同步 invoke、两段式 interrupt API、SSE 流式、状态查询四种对外接口形态。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_26
"""
from typing import TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class FlowState(TypedDict):
    """amount 审批金额；decision 审批结论；draft 审批草稿。"""
    amount: float
    decision: str
    draft: str


PAYLOAD = {"amount": 12000.0, "decision": "", "draft": ""}


def build_flow(mod, with_interrupt: bool):
    def intake(s: dict) -> dict:
        return {"draft": f"条款复核预算 {s['amount']:.0f} 元"}

    def review(s: dict) -> dict:
        if with_interrupt:
            rv = mod.interrupt({"action": "approve", "amount": s["amount"]})
            return {"decision": f"review:{rv}"}
        return {"decision": "auto-approved"}

    def finalize(s: dict) -> dict:
        return {"draft": s["draft"]}

    g = mod.StateGraph(FlowState)
    g.add_node("intake", intake)
    g.add_node("review", review)
    g.add_node("finalize", finalize)
    g.add_edge(mod.START, "intake")
    g.add_edge("intake", "review")
    g.add_edge("review", "finalize")
    g.add_edge("finalize", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


# ───────────────────────────── 对外接口封装（函数级，离线模拟） ─────────────────────────────

def start(compiled, thread_id: str, payload: dict) -> dict:
    """两段式 API 之 start：首次执行，挂起则返回 interrupted。"""
    cfg = {"configurable": {"thread_id": thread_id}}
    out = compiled.invoke(payload, cfg)
    if "__interrupt__" in out:
        it = out["__interrupt__"][0]
        return {"status": "interrupted", "interrupt": it.value, "thread_id": thread_id}
    return {"status": "done", "result_keys": sorted(out.keys()), "thread_id": thread_id}


def resume(compiled, mod, thread_id: str, decision: str) -> dict:
    """两段式 API 之 resume：带同一 thread_id 唤醒挂起任务。"""
    cfg = {"configurable": {"thread_id": thread_id}}
    out = compiled.invoke(mod.Command(resume=decision), cfg)
    return {"status": "done", "result_keys": sorted(out.keys()), "decision": out.get("decision")}


def sse_events(compiled, payload: dict, thread_id: str) -> list[str]:
    """流式形态：updates 事件转成 `data: <json>` 的 SSE 行（只保留节点名与更新键）。"""
    cfg = {"configurable": {"thread_id": thread_id}}
    lines: list[str] = []
    for chunk in compiled.stream(payload, cfg, stream_mode="updates"):
        for node, upd in chunk.items():
            lines.append(f"data: {dumps({'node': node, 'keys': sorted(upd.keys())})}")
    return lines


def state_query(compiled, thread_id: str) -> dict:
    """状态查询接口：读某线程当前快照；不存在的线程返回空 values / 空 next。"""
    snap = compiled.get_state({"configurable": {"thread_id": thread_id}})
    return {
        "values_keys": sorted(snap.values.keys()),
        "next": list(snap.next),
        "interrupts": len(snap.interrupts),
    }


def main() -> None:
    section("1. 形态一：同步 invoke（无中断，一次跑完）")
    sync = build_flow(mini, with_interrupt=False)
    out = sync.invoke(dict(PAYLOAD), {"configurable": {"thread_id": "sync-1"}})
    kv("mini 返回键", sorted(out.keys()))
    kv("mini decision", out["decision"])
    kv("mini draft", out["draft"])

    section("2. 形态二：两段式 API（start → interrupt → resume）")
    flow = build_flow(mini, with_interrupt=True)
    started = start(flow, "flow-1", dict(PAYLOAD))
    kv("mini start", dumps(started))
    resumed = resume(flow, mini, "flow-1", "approve")
    kv("mini resume", dumps(resumed))

    section("3. 形态三：流式 SSE 事件序列（updates 逐节点一行）")
    lines = sse_events(sync, dict(PAYLOAD), "sse-1")
    kv("mini 事件条数", len(lines))
    for i, line in enumerate(lines[:3]):
        kv(f"sse 行{i + 1}", line)
    if len(lines) > 3:
        kv("sse 其余行", f"... 共 {len(lines)} 行")

    section("4. 状态查询接口：挂起线程 / 已完成线程 / 不存在线程")
    start(flow, "flow-2", dict(PAYLOAD))
    kv("mini 挂起线程", dumps(state_query(flow, "flow-2")))
    kv("mini 已完成线程", dumps(state_query(flow, "flow-1")))
    kv("mini 不存在线程", dumps(state_query(flow, "no-such-thread")))

    section("5. 真实 langgraph 对照（status / 事件条数 / next 对齐）")
    if real_available():
        try:
            r_sync = build_flow(real_ns(), with_interrupt=False)
            r_out = r_sync.invoke(dict(PAYLOAD), {"configurable": {"thread_id": "r-sync-1"}})
            kv("real 同步键", sorted(r_out.keys()))
            kv("real 同步 decision", r_out["decision"])

            r_ns = real_ns()
            r_flow = build_flow(r_ns, with_interrupt=True)
            r_started = start(r_flow, "r-flow-1", dict(PAYLOAD))
            kv("real start", dumps(r_started))
            r_resumed = resume(r_flow, r_ns, "r-flow-1", "approve")
            kv("real resume", dumps(r_resumed))

            r_lines = sse_events(r_sync, dict(PAYLOAD), "r-sse-1")
            kv("real 事件条数", len(r_lines))
            start(r_flow, "r-flow-2", dict(PAYLOAD))
            kv("real 挂起线程", dumps(state_query(r_flow, "r-flow-2")))
            kv("real 已完成线程", dumps(state_query(r_flow, "r-flow-1")))
            kv("real 不存在线程", dumps(state_query(r_flow, "no-such-thread")))

            kv("same 同步键", sorted(r_out.keys()) == sorted(out.keys()))
            kv("same start 状态", r_started["status"] == started["status"])
            kv("same resume 状态", r_resumed["status"] == resumed["status"])
            kv("same 事件条数", len(r_lines) == len(lines))
            kv("same 挂起 next", state_query(r_flow, "r-flow-2")["next"] == state_query(flow, "flow-2")["next"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    else:
        kv("real", "不可用（请在 .venv 下运行）")


if __name__ == "__main__":
    main()
