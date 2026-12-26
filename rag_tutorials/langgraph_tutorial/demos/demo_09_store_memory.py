# -*- coding: utf-8 -*-
r"""demo_09_store_memory.py —— 第 9 章 Store：命名空间画像读写、前缀/关键词检索、数值 filter 与跨线程长期记忆。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_09
"""
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class MemState(TypedDict):
    """user 是 LastValue；preference/level 由 store 回填；log 用 reducer 记录节点序列。"""
    user: str
    preference: str
    level: int
    log: Annotated[list, operator.add]


def _seed(store) -> None:
    store.put(("users", "u1"), "profile", {"pref": "成本类，关注线束/BOM", "level": 3})
    store.put(("users", "u2"), "profile", {"pref": "材料类，关注铝合金冲压件", "level": 1})


def _store_reads(store) -> dict:
    _seed(store)
    by_ns = [(list(i.namespace), i.key) for i in store.search(("users",))]
    by_query = [i.key for i in store.search(("users",), query="线束")]
    by_filter = [i.key for i in store.search(("users",), filter={"level": {"$gte": 2}})]
    miss = store.get(("users", "ghost"), "profile")
    missing_ns = store.search(("ghost",))
    return {"by_ns": by_ns, "by_query": by_query, "by_filter": by_filter,
            "miss": miss, "missing_ns": missing_ns}


def _build_memory_graph(mod, store):
    def load(state: dict) -> dict:
        item = store.get(("users", state["user"]), "profile")
        if item is None:
            return {"preference": "（无画像）", "level": 0, "log": ["load"]}
        item_value = getattr(item, "value", item)
        return {"preference": item_value["pref"], "level": item_value["level"], "log": ["load"]}

    g = mod.StateGraph(MemState)
    g.add_node("load", load)
    g.add_edge(mod.START, "load")
    g.add_edge("load", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver(), store=store)


def main() -> None:
    section("1. mini InMemoryStore：命名空间 get / 前缀 search / 关键词检索 / 数值 filter")
    mini_store = mini.InMemoryStore()
    m_reads = _store_reads(mini_store)
    kv("mini", dumps(m_reads))

    section("2. 跨线程复用：同一 store 注入图，不同 thread_id 各自 invoke，画像不随线程消失")
    g = _build_memory_graph(mini, mini_store)
    cfg1 = {"configurable": {"thread_id": "t1"}}
    out1 = g.invoke({"user": "u1"}, cfg1)
    cfg2 = {"configurable": {"thread_id": "t2"}}
    out2 = g.invoke({"user": "u1"}, cfg2)
    kv("mini t1 preference", out1["preference"])
    kv("mini t2 preference", out2["preference"])
    kv("mini 跨线程一致", out1["preference"] == out2["preference"])

    section("3. 真实 langgraph InMemoryStore 对照（命中命名空间/filter key 集合对齐）")
    if real_available():
        try:
            mod = real_ns()
            real_store = mod.InMemoryStore()
            r_reads = _store_reads(real_store)
            kv("real", dumps(r_reads))
            kv("same by_ns", r_reads["by_ns"] == m_reads["by_ns"])
            kv("same by_filter", r_reads["by_filter"] == m_reads["by_filter"])
            kv("note by_query", "mini 子串严格匹配；real 词重叠打分，命中 key 集合可能不同，仅分别打印")
            rg = _build_memory_graph(mod, real_store)
            rout1 = rg.invoke({"user": "u1"}, cfg1)
            rout2 = rg.invoke({"user": "u1"}, cfg2)
            kv("real t2 preference", rout2["preference"])
            kv("same preference", rout2["preference"] == out2["preference"])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")

    section("4. 边界：不存在的命名空间/key 返回 None 或空列表；非 dict 值在 mini 被拒绝")
    try:
        mini_store.put(("users", "x"), "profile", "not a dict")
        kv("mini bad put", "未报错")
    except Exception as exc:  # noqa: BLE001
        kv("mini bad put", f"{type(exc).__name__}: {str(exc).splitlines()[0][:80]}")
    if real_available():
        try:
            real_store = real_ns().InMemoryStore()
            real_store.put(("users", "x"), "profile", "not a dict")
            kv("real bad put", "未报错（real InMemoryStore 不强制 value 为 dict）")
        except Exception as exc:  # noqa: BLE001
            kv("real bad put", f"{type(exc).__name__}: {str(exc).splitlines()[0][:80]}")


if __name__ == "__main__":
    main()
