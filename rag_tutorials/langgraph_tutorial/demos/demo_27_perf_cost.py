# -*- coding: utf-8 -*-
r"""demo_27_perf_cost.py —— 第 27 章 性能与成本：只用确定计数（检索调用次数 / 节点执行次数 / 去重文档数 / 文本预算 / checkpoint 条数 / 模型调用），不打印任何真实耗时。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_27
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, retrieve, ScriptedModel, section

import mini_langgraph as mini
from mini_langgraph import messages as mini_messages


class PerfState(TypedDict):
    """q 查询词；docs 检索文档（reducer 追加）；hits 去重文档键。"""
    q: str
    docs: Annotated[list, operator.add]
    hits: list


QUERIES = ["线束 铜价", "铝合金 轻量化", "BOM 电子电器"]
TEXT_BUDGET = 120


def _make_retriever(ledger: dict, cache: dict):
    def fn(query: str, use_cache: bool = False):
        if use_cache and query in cache:
            return cache[query]
        docs = retrieve(query, k=2)
        ledger["calls"] += 1
        cache[query] = docs
        return docs
    return fn


def build_serial(mod, ledger: dict):
    ret = _make_retriever(ledger, {})

    def node(s: dict) -> dict:
        ledger["nodes"] += 1
        docs: list = []
        for q in QUERIES:
            docs.extend(ret(q))
        return {"docs": docs, "hits": sorted({d["key"] for d in docs})}

    g = mod.StateGraph(PerfState)
    g.add_node("serial", node)
    g.add_edge(mod.START, "serial")
    g.add_edge("serial", mod.END)
    return g.compile()


def build_parallel(mod, ledger: dict):
    ret = _make_retriever(ledger, {})

    def fan(_s: dict) -> dict:
        ledger["nodes"] += 1
        return {"hits": []}

    def route(s: dict) -> list:
        return [mod.Send("pwork", {"q": q}) for q in QUERIES]

    def pwork(s: dict) -> dict:
        ledger["nodes"] += 1
        return {"docs": ret(s["q"])}

    g = mod.StateGraph(PerfState)
    g.add_node("fan", fan)
    g.add_node("pwork", pwork)
    g.add_edge(mod.START, "fan")
    g.add_conditional_edges("fan", route, ["pwork"])
    g.add_edge("pwork", mod.END)
    return g.compile()


def build_cached(mod, ledger: dict):
    ret = _make_retriever(ledger, {})

    def node(s: dict) -> dict:
        ledger["nodes"] += 1
        docs: list = []
        for _ in range(3):  # 同一查询重复三次，缓存命中不再回落检索
            docs.extend(ret(s["q"], use_cache=True))
        return {"docs": docs, "hits": sorted({d["key"] for d in docs})}

    g = mod.StateGraph(PerfState)
    g.add_node("cached", node)
    g.add_edge(mod.START, "cached")
    g.add_edge("cached", mod.END)
    return g.compile()


def run_report(compiled, ledger: dict, payload: dict) -> dict:
    out = compiled.invoke(payload)
    keys = [d["key"] for d in out["docs"]]
    return {
        "retrieval_calls": ledger["calls"],
        "node_executions": ledger["nodes"],
        "unique_docs": len(set(keys)),
        "docs": sorted(set(keys)),
    }


def build_checkpoint_graph(mod):
    class CpState(TypedDict):
        step: int
        note: str

    def n(s: dict) -> dict:
        return {"note": f"step-{s['step']}"}

    g = mod.StateGraph(CpState)
    g.add_node("n", n)
    g.add_edge(mod.START, "n")
    g.add_edge("n", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def checkpoint_ledger(compiled, thread_id: str, invokes: int) -> dict:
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


def model_ledger(replies: list[str], rounds: int) -> dict:
    model = ScriptedModel(replies)
    for i in range(rounds):
        model.invoke([mini_messages.HumanMessage(content=f"问题{i}")])
    return {
        "model_calls": model.calls,
        "seen_turns": len(model.seen),
        "input_messages": sum(len(m) for m in model.seen),
    }


def main() -> None:
    payload = {"q": "线束 铜价", "docs": [], "hits": []}

    section("1. 三种检索实现的调用账本（串行 / Send 并行 / 缓存去重）")
    serial_ledger: dict = {"calls": 0, "nodes": 0}
    serial = build_serial(mini, serial_ledger)
    serial_report = run_report(serial, serial_ledger, payload)
    kv("mini 串行", dumps(serial_report))

    par_ledger: dict = {"calls": 0, "nodes": 0}
    parallel = build_parallel(mini, par_ledger)
    par_report = run_report(parallel, par_ledger, payload)
    kv("mini 并行", dumps(par_report))

    cache_ledger: dict = {"calls": 0, "nodes": 0}
    cached = build_cached(mini, cache_ledger)
    cache_report = run_report(cached, cache_ledger, payload)
    kv("mini 缓存", dumps(cache_report))

    section("2. 文本预算：截断到 120 字前后的字符数与 token 估算（口径：字符数 / 2，中文近似 2 字 1 token）")
    all_docs = serial.invoke(dict(payload))["docs"]
    full_text = "".join(d["text"] for d in all_docs)
    trimmed = full_text[:TEXT_BUDGET]
    kv("mini 截断前字符数", len(full_text))
    kv("mini 截断后字符数", len(trimmed))
    kv("mini token 估算(字符口径)", len(trimmed))
    kv("mini token 估算(折半口径)", len(trimmed) // 2)

    section("3. 检查点账本：3 次 invoke 后的 checkpoint 条数、state 键数与 state 大小")
    cp_mini = checkpoint_ledger(build_checkpoint_graph(mini), "cp-mini", 3)
    kv("mini", dumps(cp_mini))

    section("4. 模型调用账本：脚本化模型被调用次数与累计输入消息数")
    ml = model_ledger(["依据 d_harness：线束调价", "依据 d_alum：铝合金轻量化", "依据 d_bom：BOM 增量"], 3)
    kv("mini", dumps(ml))

    section("5. 真实 langgraph 对照（调用次数 / 节点数 / 去重文档数对齐；checkpoint 条数两侧可能不同）")
    if real_available():
        try:
            r_ns = real_ns()
            r_serial_ledger: dict = {"calls": 0, "nodes": 0}
            r_serial = build_serial(r_ns, r_serial_ledger)
            r_serial_report = run_report(r_serial, r_serial_ledger, payload)
            kv("real 串行", dumps(r_serial_report))

            r_par_ledger: dict = {"calls": 0, "nodes": 0}
            r_parallel = build_parallel(r_ns, r_par_ledger)
            r_par_report = run_report(r_parallel, r_par_ledger, payload)
            kv("real 并行", dumps(r_par_report))

            r_cache_ledger: dict = {"calls": 0, "nodes": 0}
            r_cached = build_cached(r_ns, r_cache_ledger)
            r_cache_report = run_report(r_cached, r_cache_ledger, payload)
            kv("real 缓存", dumps(r_cache_report))

            r_cp = checkpoint_ledger(build_checkpoint_graph(r_ns), "cp-real", 3)
            kv("real 检查点", dumps(r_cp))

            kv("same 串行账本", r_serial_report == serial_report)
            kv("same 并行账本", r_par_report == par_report)
            kv("same 缓存账本", r_cache_report == cache_report)
            kv("same state 键数", r_cp["state_keys"] == cp_mini["state_keys"])
            kv("same state 大小", r_cp["state_size_chars"] == cp_mini["state_size_chars"])
            kv("checkpoint 条数差异(real-mini)", r_cp["checkpoints"] - cp_mini["checkpoints"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    else:
        kv("real", "不可用（请在 .venv 下运行）")


if __name__ == "__main__":
    main()
