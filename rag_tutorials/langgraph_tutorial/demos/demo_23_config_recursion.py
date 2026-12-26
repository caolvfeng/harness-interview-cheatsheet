# -*- coding: utf-8 -*-
r"""demo_23_config_recursion.py —— 第 23 章 配置与递归控制：thread_id、recursion_limit、configurable 与 context。

演示：① thread_id 绑定检查点；② 无停止条件的 a→b→a 在 recursion_limit=5 下抛
GraphRecursionError；③ 带计数器的同一张图到第 3 步收口；④ configurable.tenant 与运行时
context 在节点内读取。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_23
"""
import warnings
warnings.filterwarnings("ignore")
from typing import TypedDict

from _support import kv, real_available, real_ns, section


class CtxSchema(TypedDict):
    env: str


def _build_loop(mod, stop: bool, checkpointer=None):
    class LoopState(TypedDict):
        step: int

    def node_a(state: dict) -> dict:
        return {"step": state["step"] + 1}

    def node_b(state: dict) -> dict:
        return {"step": state["step"] + 1}

    def after_a(state: dict) -> str:
        return mod.END if stop and state["step"] >= 3 else "node_b"

    g = mod.StateGraph(LoopState)
    g.add_node("node_a", node_a)
    g.add_node("node_b", node_b)
    g.add_edge(mod.START, "node_a")
    g.add_conditional_edges("node_a", after_a, ["node_b", mod.END])
    g.add_edge("node_b", "node_a")
    return g.compile(checkpointer=checkpointer)


def _build_config(mod):
    class CfgState(TypedDict):
        tenant: str
        ctx: str

    if hasattr(mod, "get_config"):
        get_config = mod.get_config
    else:
        from langgraph.config import get_config  # real side

    def cfg_node(state: dict, runtime) -> dict:
        cfg = get_config()
        tenant = cfg.get("configurable", {}).get("tenant", "?")
        ctx = runtime.context.get("env") if isinstance(runtime.context, dict) else str(runtime.context)
        return {"tenant": tenant, "ctx": ctx}

    g = mod.StateGraph(CfgState, context_schema=CtxSchema)
    g.add_node("cfg", cfg_node)
    g.add_edge(mod.START, "cfg")
    g.add_edge("cfg", mod.END)
    return g.compile()


def main() -> None:
    import mini_langgraph as mini

    section("1. thread_id 绑定检查点（mini）")
    compiled = _build_loop(mini, stop=True, checkpointer=mini.InMemorySaver())
    out = compiled.invoke(
        {"step": 0},
        config={"configurable": {"thread_id": "demo23-t1", "tenant": "byd"}},
    )
    snapshot = compiled.get_state({"configurable": {"thread_id": "demo23-t1"}})
    kv("mini state", {"step": out["step"], "next": list(snapshot.next)})

    section("2. 无限循环：recursion_limit=5 抛 GraphRecursionError（mini）")
    loop = _build_loop(mini, stop=False)
    try:
        loop.invoke({"step": 0}, config={"recursion_limit": 5})
        kv("mini infinite", "未报错")
    except Exception as exc:  # noqa: BLE001
        kv("mini infinite", f"{type(exc).__name__}: {str(exc).splitlines()[0][:110]}")

    section("3. 计数器到第 3 步收口（mini）")
    counted = _build_loop(mini, stop=True)
    counted_out = counted.invoke({"step": 0}, config={"recursion_limit": 10})
    kv("mini counted", {"step": counted_out["step"]})

    section("4. configurable 与 context 读取（mini）")
    cfg_graph = _build_config(mini)
    cfg_out = cfg_graph.invoke(
        {"tenant": "", "ctx": ""},
        config={"configurable": {"tenant": "byd"}},
        context={"env": "离线环境"},
    )
    kv("mini cfg", cfg_out)

    section("5. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            real_loop = _build_loop(mod, stop=False)
            try:
                real_loop.invoke({"step": 0}, config={"recursion_limit": 5})
                kv("real infinite", "未报错")
            except Exception as exc:  # noqa: BLE001
                kv("real infinite", f"{type(exc).__name__}: {str(exc).splitlines()[0][:110]}")
            real_counted = _build_loop(mod, stop=True)
            rc = real_counted.invoke({"step": 0}, config={"recursion_limit": 10})
            kv("real counted", {"step": rc["step"]})
            real_cfg = _build_config(mod).invoke(
                {"tenant": "", "ctx": ""},
                config={"configurable": {"tenant": "byd"}},
                context={"env": "离线环境"},
            )
            kv("real cfg", real_cfg)
            kv("same counted", counted_out["step"] == rc["step"])
            kv("same cfg", cfg_out["tenant"] == real_cfg["tenant"] and cfg_out["ctx"] == real_cfg["ctx"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")


if __name__ == "__main__":
    main()
