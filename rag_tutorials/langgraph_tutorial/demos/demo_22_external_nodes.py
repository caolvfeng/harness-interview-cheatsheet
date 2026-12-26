# -*- coding: utf-8 -*-
r"""demo_22_external_nodes.py —— 第 22 章 外部组件接入：工具包装、重试策略、Store 读写与非法返回类型。

模拟离线外部系统：① ToolNode 包装外部报价函数；② 节点用 RetryPolicy 在 RuntimeError 上重试，
首次失败第二次成功；③ 节点经 runtime.store 读写 InMemoryStore；④ 节点返回 list 触发
InvalidUpdateError，记录失败文案。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_22
"""
import warnings
warnings.filterwarnings("ignore")
import operator
from typing import Annotated, TypedDict

from _support import kv, real_available, real_ns, section


def external_quote(supplier: str) -> str:
    """离线模拟外部报价系统：返回供应商报价条目。"""
    return f"供应商 {supplier} 报价 12.50 元/米（离线模拟）"

def _retry_policy(mod):
    policy = getattr(mod, "RetryPolicy", None)
    if policy is None:
        from langgraph.types import RetryPolicy
        return RetryPolicy(max_attempts=3, retry_on=RuntimeError)
    return policy(max_attempts=3, retry_on=RuntimeError)

def _build_retry(mod):
    class RetryState(TypedDict):
        attempts: int
        out: str

    calls = {"n": 0}

    def flaky(state: dict) -> dict:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("外部系统首次调用失败（模拟）")
        return {"attempts": calls["n"], "out": "外部报价已获取"}

    g = mod.StateGraph(RetryState)
    g.add_node("flaky", flaky, retry_policy=_retry_policy(mod))
    g.add_edge(mod.START, "flaky")
    g.add_edge("flaky", mod.END)
    return g.compile(), calls


def _build_store(mod, store):
    class StoreState(TypedDict):
        scope: str

    def write_node(state: dict, runtime) -> dict:
        runtime.store.put(("cost", "bu"), "last", {"scope": "线束", "owner": "成本工程部"})
        return {}

    def read_node(state: dict, runtime) -> dict:
        item = runtime.store.get(("cost", "bu"), "last")
        return {"scope": item.value["scope"] if item else "空"}

    g = mod.StateGraph(StoreState)
    g.add_node("write", write_node)
    g.add_node("read", read_node)
    g.add_edge(mod.START, "write")
    g.add_edge("write", "read")
    g.add_edge("read", mod.END)
    return g.compile(store=store)

def _illegal_return(mod) -> str:
    class Bad(TypedDict):
        log: Annotated[list, operator.add]

    def bad(state: dict) -> list:
        return ["not", "a", "dict"]

    g = mod.StateGraph(Bad)
    g.add_node("bad", bad)
    g.add_edge(mod.START, "bad")
    g.add_edge("bad", mod.END)
    try:
        g.compile().invoke({"log": []})
        return "未报错"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc).splitlines()[0][:110]}"


def main() -> None:
    import mini_langgraph as mini
    from mini_langgraph import messages as mini_messages

    section("1. ToolNode 包装外部报价函数（mini）")
    mini_tool = mini.tool(external_quote)
    node = mini.ToolNode([mini_tool])
    state = {"messages": [mini_messages.AIMessage(content="", tool_calls=[
        {"name": "external_quote", "args": {"supplier": "A 厂"}, "id": "call-1"}])]}
    out = node.invoke(state)
    kv("mini toolnode", [m.content for m in out["messages"]])

    section("2. RetryPolicy：首次 RuntimeError，第二次成功（mini）")
    retry_graph, calls = _build_retry(mini)
    retry_out = retry_graph.invoke({"attempts": 0, "out": ""})
    kv("mini retry", {"attempts": retry_out["attempts"], "out": retry_out["out"], "calls": calls["n"]})

    section("3. Store 读写：compile(store=...) + runtime.store（mini）")
    mini_store = mini.InMemoryStore()
    store_graph = _build_store(mini, mini_store)
    store_out = store_graph.invoke({"scope": ""})
    kv("mini store", store_out)

    section("4. 失败路径：节点返回 list 而非 dict（mini）")
    kv("mini illegal", _illegal_return(mini))

    section("5. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            retry_graph_r, calls_r = _build_retry(mod)
            retry_r = retry_graph_r.invoke({"attempts": 0, "out": ""})
            kv("real retry", {"attempts": retry_r["attempts"], "out": retry_r["out"], "calls": calls_r["n"]})
            real_store = mod.InMemoryStore()
            store_r = _build_store(mod, real_store).invoke({"scope": ""})
            kv("real store", store_r)
            kv("real illegal", _illegal_return(mod))
            kv("same retry", retry_out["attempts"] == retry_r["attempts"])
            kv("same store", store_out["scope"] == store_r["scope"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")


if __name__ == "__main__":
    main()
