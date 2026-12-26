# -*- coding: utf-8 -*-
r"""demo_20_reflection_loop.py —— 第 20 章 反思与自我修正：生成 → 评审 → 不合格回炉，达到上限收口。

规则评审：回答中必须包含数字。第一条路径第 1 版不合格、第 2 版通过；第二条路径始终
不合格，达到 max_revisions 后停止，passed=False。条件边判断 ``passed or revisions >= max_revisions``。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_20
"""
import warnings
warnings.filterwarnings("ignore")
import operator
from typing import Annotated, TypedDict

from _support import ScriptedModel, kv, real_available, real_ns, section


def _build(mod, messages_mod, replies, max_revisions: int):
    class ReflectState(TypedDict):
        answer: str
        passed: bool
        revisions: int
        max_revisions: int
        notes: Annotated[list, operator.add]

    model = ScriptedModel(replies)

    def generator(state: dict) -> dict:
        reply = model.invoke([messages_mod.HumanMessage(content="请给出成本结论")])
        return {"answer": reply.content, "revisions": state.get("revisions", 0) + 1}

    def critique(state: dict) -> dict:
        passed = any(ch.isdigit() for ch in state["answer"])
        return {"passed": passed,
                "notes": [f"critique: 第 {state['revisions']} 版 含数字={passed}"]}

    def after_critique(state: dict) -> str:
        if state["passed"] or state["revisions"] >= state["max_revisions"]:
            return mod.END
        return "generator"

    g = mod.StateGraph(ReflectState)
    g.add_node("generator", generator)
    g.add_node("critique", critique)
    g.add_edge(mod.START, "generator")
    g.add_edge("generator", "critique")
    g.add_conditional_edges("critique", after_critique, ["generator", mod.END])
    return g.compile()


def _run(mod, messages_mod, replies, max_revisions: int) -> dict:
    graph = _build(mod, messages_mod, replies, max_revisions)
    out = graph.invoke({"answer": "", "passed": False, "revisions": 0,
                        "max_revisions": max_revisions, "notes": []})
    return {"answer": out["answer"], "passed": out["passed"],
            "revisions": out["revisions"], "notes": out["notes"]}


def _replies(messages_mod, v1: str, v2: str, v3: str | None = None):
    replies = [messages_mod.AIMessage(content=v1), messages_mod.AIMessage(content=v2)]
    if v3 is not None:
        replies.append(messages_mod.AIMessage(content=v3))
    return replies


def main() -> None:
    import mini_langgraph as mini
    from mini_langgraph import messages as mini_messages

    section("1. 第 1 版不合格，第 2 版通过（mini）")
    a_replies = _replies(mini_messages, "线束成本受铜价影响", "铜价涨 10% 时线束涨 4%–6%")
    mini_a = _run(mini, mini_messages, a_replies, 2)
    kv("mini A", mini_a)

    section("2. 始终不合格，达到上限后停止（mini）")
    b_replies = _replies(mini_messages, "成本受原材料影响", "报价需要复核", "结论待补充")
    mini_b = _run(mini, mini_messages, b_replies, 2)
    kv("mini B", mini_b)

    section("3. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            from langchain_core import messages as real_messages
            real_a = _run(mod, real_messages, _replies(real_messages, "线束成本受铜价影响", "铜价涨 10% 时线束涨 4%–6%"), 2)
            real_b = _run(mod, real_messages, _replies(real_messages, "成本受原材料影响", "报价需要复核", "结论待补充"), 2)
            kv("real A", real_a)
            kv("real B", real_b)
            kv("same A", (mini_a["passed"], mini_a["revisions"]) == (real_a["passed"], real_a["revisions"]))
            kv("same B", (mini_b["passed"], mini_b["revisions"]) == (real_b["passed"], real_b["revisions"]))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")


if __name__ == "__main__":
    main()
