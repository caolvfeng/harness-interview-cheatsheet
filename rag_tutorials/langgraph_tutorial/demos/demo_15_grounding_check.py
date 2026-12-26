# -*- coding: utf-8 -*-
r"""demo_15_grounding_check.py —— 第 15 章 生成后检查：引用证据/数字才算 grounded，未通过修订一次，再失败终止。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_15
"""
from typing import Annotated, TypedDict

from _support import ScriptedModel, dumps, kv, real_available, real_ns, retrieve, section

import mini_langgraph as mini


class CheckState(TypedDict):
    question: str
    docs: list
    answer: str
    grounded: bool
    retry_count: int
    final_answer: str


NUMBERS = ("10%", "4%", "6%")


def _grounded(answer: str, docs: list) -> bool:
    keys = {d["key"] for d in docs}
    if any(k in answer for k in keys):
        return True
    if any(num in answer for num in NUMBERS):
        return True
    if "依据" in answer:
        return True
    return False


def _gate(state: dict) -> str:
    if state["grounded"]:
        return "pass"
    if state["retry_count"] < 1:
        return "revise"
    return "terminate"


def _build(mod, messages_mod, replies):
    model = ScriptedModel(replies)

    def generate(state: dict) -> dict:
        reply = model.invoke([messages_mod.HumanMessage(content=state["question"])])
        return {"answer": reply.content, "retry_count": 0}

    def revise(state: dict) -> dict:
        reply = model.invoke([messages_mod.HumanMessage(content=state["question"])])
        return {"answer": reply.content, "retry_count": 1}

    def check(state: dict) -> dict:
        ok = _grounded(state["answer"], state["docs"])
        return {"grounded": ok, "final_answer": state["answer"]}

    def terminate(state: dict) -> dict:
        return {"grounded": False, "final_answer": f"未通过依据校验：{state['answer']}"}

    g = mod.StateGraph(CheckState)
    g.add_node("generate", generate)
    g.add_node("revise", revise)
    g.add_node("check", check)
    g.add_node("terminate", terminate)
    g.add_edge(mod.START, "generate")
    g.add_edge("generate", "check")
    g.add_conditional_edges("check", _gate, {"pass": mod.END, "revise": "revise", "terminate": "terminate"})
    g.add_edge("revise", "check")
    g.add_edge("terminate", mod.END)
    return g.compile()


def _run(mod, messages_mod, replies, question: str) -> dict:
    docs = retrieve(question, k=2)
    g = _build(mod, messages_mod, replies)
    out = g.invoke({"question": question, "docs": docs, "answer": "", "grounded": False,
                     "retry_count": 0, "final_answer": ""})
    return {"grounded": out["grounded"], "retry_count": out["retry_count"],
            "final_answer": out["final_answer"]}


def main() -> None:
    from mini_langgraph import messages as mini_messages

    question = "铜价对线束单价有什么影响"
    grounded_reply = "依据 d_harness：铜价上涨 10%，低压线束单价上涨 4% 到 6%"
    ungrounded_reply = "线束成本受铜价波动影响，需要结合报价综合判断"
    paths = {
        "A 一次通过": [mini_messages.AIMessage(content=grounded_reply)],
        "B 首答不通过→修订通过": [mini_messages.AIMessage(content=ungrounded_reply),
                               mini_messages.AIMessage(content=grounded_reply)],
        "C 两次都不通过→终止": [mini_messages.AIMessage(content=ungrounded_reply),
                             mini_messages.AIMessage(content="材料成本需结合供应商报价综合判断")],
    }

    section("1. mini：三条 grounding 路径（pass / revise 后 pass / 终止）")
    mini_results = {}
    for label, replies in paths.items():
        r = _run(mini, mini_messages, replies, question)
        mini_results[label] = r
        kv(label, dumps(r))

    section("2. 真实 langgraph 对照：grounded 与 retry_count 对齐")
    if real_available():
        try:
            from langchain_core import messages as real_messages
            mod = real_ns()
            real_paths = {
                "A 一次通过": [real_messages.AIMessage(content=grounded_reply)],
                "B 首答不通过→修订通过": [real_messages.AIMessage(content=ungrounded_reply),
                                     real_messages.AIMessage(content=grounded_reply)],
                "C 两次都不通过→终止": [real_messages.AIMessage(content=ungrounded_reply),
                                    real_messages.AIMessage(content="材料成本需结合供应商报价综合判断")],
            }
            for label, replies in real_paths.items():
                r = _run(mod, real_messages, replies, question)
                m = mini_results[label]
                kv(label, dumps(r))
                kv(f"{label} same grounded", r["grounded"] == m["grounded"])
                kv(f"{label} same retry_count", r["retry_count"] == m["retry_count"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
