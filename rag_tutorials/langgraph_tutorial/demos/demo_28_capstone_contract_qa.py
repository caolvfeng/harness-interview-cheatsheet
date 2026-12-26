# -*- coding: utf-8 -*-
r"""demo_28_capstone_contract_qa.py —— 第 28 章 综合案例：成本条款问答全图（澄清→改写→并行检索→打分补查→引用→人工审批→驳回修订）。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_28
"""
import operator
from typing import Annotated, TypedDict

from _support import (
    corpus_items, dumps, kv, real_available, real_ns, retrieve, section, vec_search,
)

import mini_langgraph as mini


CORPUS = {d["key"]: d for d in corpus_items()}
LOW_SCORE = 0.45


def merge_docs(a: list, b: list) -> list:
    """去重 reducer：按 doc key 合并，后写覆盖同键。"""
    by = {d["key"]: d for d in (a or [])}
    for d in (b or []):
        by[d["key"]] = d
    return list(by.values())


class ContractState(TypedDict):
    """query 原始问题；category 澄清品类；rewritten 改写查询；q 扇出载荷；docs 去重文档；
    scores 文档分；answer 答案；approved 审批结论；insufficient 证据不足；revision 修订次数；logs 阶段日志。"""
    query: str
    category: str
    rewritten: str
    q: str
    docs: Annotated[list, merge_docs]
    scores: list
    answer: str
    approved: bool
    insufficient: bool
    revision: int
    rounds: int
    logs: Annotated[list, operator.add]


INITIAL = {
    "query": "这个件涨价多少？", "category": "", "rewritten": "", "q": "",
    "docs": [], "scores": [], "answer": "", "approved": False,
    "insufficient": False, "revision": 0, "rounds": 0, "logs": [],
}


def build_graph(mod):
    def clarify(state: dict) -> dict:
        if not state.get("category"):
            rv = mod.interrupt({"question": "请补充料号或品类", "query": state["query"]})
            return {"category": rv, "logs": [f"clarify:用户补充品类={rv}"]}
        return {"logs": ["clarify:问题已含品类"]}

    def rewrite(state: dict) -> dict:
        rewritten = f"{state['category']} {state['query']}"
        return {"rewritten": rewritten, "q": rewritten, "logs": ["rewrite:补全为完整查询"]}

    def fan(state: dict) -> dict:
        return {"logs": ["fan:扇出 bm25 与 vector 两路检索"]}

    def bm25_node(state: dict) -> dict:
        return {"docs": retrieve(state["q"], k=2)}

    def vector_node(state: dict) -> dict:
        hits = vec_search(state["q"], k=2)
        docs = [dict(CORPUS[key], score=score) for key, score in hits]
        return {"docs": docs}

    def grade(state: dict) -> dict:
        docs = state.get("docs") or []
        scores = [round(float(d.get("score", 0)), 4) for d in docs]
        max_score = max(scores) if scores else 0.0
        insufficient = bool(state.get("insufficient")) or max_score < LOW_SCORE
        return {
            "scores": scores,
            "insufficient": insufficient,
            "rounds": state.get("rounds", 0) + 1,
            "logs": [f"grade:max={max_score:.4f}"],
        }

    def grade_router(state: dict) -> str:
        if state["insufficient"] and state.get("rounds", 0) < 2:
            return "supplement"
        return "cite"

    def supplement(state: dict) -> dict:
        extra = retrieve("成本 报价 材料 线束 连接器", k=2)
        return {"docs": extra, "logs": ["supplement:宽口径补查一次"]}

    def cite(state: dict) -> dict:
        docs = state.get("docs") or []
        prefix = "修订版：" if state.get("revision", 0) > 0 else ""
        if state.get("insufficient") or not docs:
            answer = "依据不足：现有材料无法支撑该结论，建议补充料号后再核价。"
        else:
            keys = "、".join(d["key"] for d in docs)
            answer = f"{prefix}依据 {keys}：{docs[0]['text'][:18]}"
        return {"answer": answer, "logs": ["cite:生成带引用答案"]}

    def approval(state: dict) -> dict:
        rv = mod.interrupt({"action": "approve", "draft": state["answer"]})
        if rv == "approve":
            return {"approved": True}
        return mod.Command(update={"approved": False}, goto="revise")

    def revise(state: dict) -> dict:
        return {
            "answer": f"修订版：{state['answer']}",
            "revision": state.get("revision", 0) + 1,
            "logs": ["revise:按驳回意见修订后重新生成"],
        }

    g = mod.StateGraph(ContractState)
    g.add_node("clarify", clarify)
    g.add_node("rewrite", rewrite)
    g.add_node("fan", fan)
    g.add_node("bm25", bm25_node)
    g.add_node("vector", vector_node)
    g.add_node("grade", grade)
    g.add_node("supplement", supplement)
    g.add_node("cite", cite)
    g.add_node("approval", approval)
    g.add_node("revise", revise)

    g.add_edge(mod.START, "clarify")
    g.add_edge("clarify", "rewrite")
    g.add_edge("rewrite", "fan")
    g.add_conditional_edges("fan", lambda s: [
        mod.Send("bm25", {"q": s["rewritten"]}),
        mod.Send("vector", {"q": s["rewritten"]}),
    ], ["bm25", "vector"])
    g.add_edge(["bm25", "vector"], "grade")
    g.add_conditional_edges("grade", grade_router, ["supplement", "cite"])
    g.add_edge("supplement", "grade")
    g.add_edge("cite", "approval")
    g.add_edge("revise", "cite")
    g.add_edge("approval", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def run_thread(compiled, mod, thread_id: str, resumptions: list, payload: dict) -> list[dict]:
    cfg = {"configurable": {"thread_id": thread_id}}
    trace: list[dict] = [compiled.invoke(dict(payload), cfg)]
    for rv in resumptions:
        trace.append(compiled.invoke(mod.Command(resume=rv), cfg))
    return trace


def summarize(out: dict) -> dict:
    return {
        "docs": [d["key"] for d in out.get("docs", [])],
        "scores": out.get("scores", []),
        "answer": out.get("answer", ""),
        "approved": out.get("approved", False),
        "insufficient": out.get("insufficient", False),
        "revision": out.get("revision", 0),
        "logs": out.get("logs", []),
    }


def main() -> None:
    section("1. 图结构与阶段")
    kv("nodes", ["clarify", "rewrite", "fan", "bm25", "vector", "grade", "supplement", "cite", "approval", "revise"])
    kv("edges", ["clarify→rewrite→fan→(bm25,vector)→grade→supplement?→cite→approval→END/revise→cite"])

    section("2. 线程 A：澄清品类 → 并行检索 → 审批通过")
    graph = build_graph(mini)
    trace_a = run_thread(graph, mini, "thread-a", ["线束", "approve"], INITIAL)
    for i, out in enumerate(trace_a):
        kv(f"step{i}", dumps(summarize(out)))
    final_a = summarize(trace_a[-1])

    section("3. 线程 B：审批驳回 → 修订 → 再审通过（新线程）")
    trace_b = run_thread(graph, mini, "thread-b", ["线束", "reject", "approve"], INITIAL)
    for i, out in enumerate(trace_b):
        kv(f"step{i}", dumps(summarize(out)))
    final_b = summarize(trace_b[-1])

    section("4. 线程 C：离题问题 → 低分补查 → 仍不足 → 兜底答案")
    off_topic = dict(INITIAL, query="今天天气怎么样")
    trace_c = run_thread(graph, mini, "thread-c", ["咨询", "approve"], off_topic)
    for i, out in enumerate(trace_c):
        kv(f"step{i}", dumps(summarize(out)))
    final_c = summarize(trace_c[-1])

    section("5. 闭环结论")
    kv("mini A 最终答案", final_a["answer"])
    kv("mini A approved", final_a["approved"])
    kv("mini B 最终答案", final_b["answer"])
    kv("mini B approved", final_b["approved"])
    kv("mini B revision", final_b["revision"])
    kv("mini B docs", final_b["docs"])
    kv("mini C 兜底", final_c["insufficient"])
    kv("mini C 答案", final_c["answer"])

    section("6. 真实 langgraph 对照（最终答案 / approved / docs 对齐）")
    if real_available():
        try:
            r_ns = real_ns()
            r_graph = build_graph(r_ns)
            r_trace = run_thread(r_graph, r_ns, "thread-r", ["线束", "approve"], INITIAL)
            r_final = summarize(r_trace[-1])
            kv("real 最终答案", r_final["answer"])
            kv("real approved", r_final["approved"])
            kv("real docs", r_final["docs"])
            kv("same answer", r_final["answer"] == final_a["answer"])
            kv("same approved", r_final["approved"] == final_a["approved"])
            kv("same docs", r_final["docs"] == final_a["docs"])
            kv("same insufficient", r_final["insufficient"] == final_a["insufficient"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    else:
        kv("real", "不可用（请在 .venv 下运行）")


if __name__ == "__main__":
    main()
