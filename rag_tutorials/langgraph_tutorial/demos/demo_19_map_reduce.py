# -*- coding: utf-8 -*-
r"""demo_19_map_reduce.py —— 第 19 章 并行 map-reduce：条件边扇出 Send，map 汇总后 reduce 去重排序。

四个成本问题经条件边扇出为四个并行 map 任务（Send 负载直接作为节点输入），map 结果用
operator.add 折叠进 mapped 通道，汇合后 reduce 节点去重排序；另演示 items 为空时直接
进入 reduce 的边界。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_19
"""
import warnings
warnings.filterwarnings("ignore")
import operator
from typing import Annotated, TypedDict

from _support import COST_CORPUS, bm25_scores, kv, real_available, real_ns, section


def _build(mod):
    class MapState(TypedDict):
        items: list[str]
        mapped: Annotated[list, operator.add]
        reduced: list[str]

    def route(state: dict):
        if not state["items"]:
            return "reduce"
        return [mod.Send("map_one", {"item": it}) for it in state["items"]]

    def map_one(payload: dict) -> dict:
        item = payload["item"]
        hits = bm25_scores(item, COST_CORPUS)[:1]
        key = hits[0][0] if hits else "none"
        return {"mapped": [f"{item}->{key}"]}

    def reduce_node(state: dict) -> dict:
        return {"reduced": sorted(set(state["mapped"]))}

    g = mod.StateGraph(MapState)
    g.add_node("map_one", map_one)
    g.add_node("reduce", reduce_node)
    g.add_conditional_edges(mod.START, route, ["map_one", "reduce"])
    g.add_edge("map_one", "reduce")
    g.add_edge("reduce", mod.END)
    return g.compile()


def _run(mod, items: str) -> dict:
    graph = _build(mod)
    chunks = list(graph.stream({"items": items, "mapped": [], "reduced": []}, stream_mode="updates"))
    send_count = sum(1 for c in chunks if "map_one" in c)
    final = graph.invoke({"items": items, "mapped": [], "reduced": []})
    return {"send_count": send_count, "mapped": final["mapped"], "reduced": final["reduced"]}


def main() -> None:
    import mini_langgraph as mini

    questions = ["线束 铜价", "BOM 电子电器", "供应商报价 良率", "成本预测 锂价"]

    section("1. 四路扇出：map → reduce（mini）")
    mini_out = _run(mini, questions)
    kv("mini send_count", mini_out["send_count"])
    kv("mini mapped", mini_out["mapped"])
    kv("mini reduced", mini_out["reduced"])

    section("2. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            real_out = _run(mod, questions)
            kv("real send_count", real_out["send_count"])
            kv("real mapped", real_out["mapped"])
            kv("real reduced", real_out["reduced"])
            kv("same", sorted(mini_out["mapped"]) == sorted(real_out["mapped"]))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")

    section("3. 边界：items 为空，直接进入 reduce")
    mini_empty = _run(mini, [])
    kv("mini empty", mini_empty)
    if real_available():
        mod = real_ns()
        try:
            real_empty = _run(mod, [])
            kv("real empty", real_empty)
            kv("same empty", mini_empty["reduced"] == real_empty["reduced"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")


if __name__ == "__main__":
    main()
