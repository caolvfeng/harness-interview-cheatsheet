# -*- coding: utf-8 -*-
r"""demo_21_plan_execute.py —— 第 21 章 规划与执行：planner 产出计划，executor 逐步执行，synthesize 汇总。

planner 给出三步计划；executor 每轮执行一步并用 cursor 计数，条件边判断未走完则回到
executor，走完后进入 synthesize；另演示计划为空时直接汇总的边界。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_21
"""
import warnings
warnings.filterwarnings("ignore")
import operator
from typing import Annotated, TypedDict

from _support import kv, real_available, real_ns, section

FIXED_PLAN = ["检索线束铜价条款", "计算 10% 涨价的影响", "汇总结论"]


def _build(mod, empty_plan: bool):
    class PlanState(TypedDict):
        plan: list[str]
        cursor: int
        results: Annotated[list, operator.add]
        note: str

    def planner(state: dict) -> dict:
        plan = [] if empty_plan else list(FIXED_PLAN)
        return {"plan": plan, "cursor": 0}

    def executor(state: dict) -> dict:
        step = state["plan"][state["cursor"]]
        return {"results": [f"step {state['cursor'] + 1}: {step} 完成"],
                "cursor": state["cursor"] + 1}

    def after_planner(state: dict) -> str:
        return "executor" if state["plan"] else "synthesize"

    def after_executor(state: dict) -> str:
        return "executor" if state["cursor"] < len(state["plan"]) else "synthesize"

    def synthesize(state: dict) -> dict:
        if not state["plan"]:
            return {"note": "计划为空，无需执行"}
        return {"note": "；".join(state["results"])}

    g = mod.StateGraph(PlanState)
    g.add_node("planner", planner)
    g.add_node("executor", executor)
    g.add_node("synthesize", synthesize)
    g.add_edge(mod.START, "planner")
    g.add_conditional_edges("planner", after_planner, ["executor", "synthesize"])
    g.add_conditional_edges("executor", after_executor, ["executor", "synthesize"])
    g.add_edge("synthesize", mod.END)
    return g.compile()


def _run(mod, empty_plan: bool) -> dict:
    graph = _build(mod, empty_plan)
    out = graph.invoke({"plan": [], "cursor": 0, "results": [], "note": ""})
    return {"plan": out["plan"], "cursor": out["cursor"],
            "results": out["results"], "note": out["note"]}


def main() -> None:
    import mini_langgraph as mini

    section("1. 正常路径：三步计划逐步执行（mini）")
    mini_normal = _run(mini, False)
    kv("mini normal", mini_normal)

    section("2. 边界：计划为空（mini）")
    mini_empty = _run(mini, True)
    kv("mini empty", mini_empty)

    section("3. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            real_normal = _run(mod, False)
            real_empty = _run(mod, True)
            kv("real normal", real_normal)
            kv("real empty", real_empty)
            kv("same normal", mini_normal["results"] == real_normal["results"])
            kv("same empty", mini_empty["note"] == real_empty["note"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")


if __name__ == "__main__":
    main()
