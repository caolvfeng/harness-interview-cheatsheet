# -*- coding: utf-8 -*-
r"""demo_10_stream_modes.py —— 第 10 章 流式模式：updates / values / custom / debug / tasks 事件摘要与 messages 边界。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_10
"""
import contextlib
import io
import operator
from typing import Annotated, TypedDict

from _support import dumps, kv, real_available, real_ns, section

import mini_langgraph as mini


class FlowState(TypedDict):
    log: Annotated[list, operator.add]


def _build(mod, writer_getter):
    def node_a(_s: dict) -> dict:
        return {"log": ["a"]}

    def node_b(_s: dict) -> dict:
        writer = writer_getter()
        writer({"node": "b", "note": "并行分支 b 写自定义进度事件"})
        return {"log": ["b"]}

    def node_c(_s: dict) -> dict:
        return {"log": ["c"]}

    def node_d(_s: dict) -> dict:
        return {"log": ["d"]}

    g = mod.StateGraph(FlowState)
    g.add_node("a", node_a)
    g.add_node("b", node_b)
    g.add_node("c", node_c)
    g.add_node("d", node_d)
    g.add_edge(mod.START, "a")
    g.add_edge("a", "b")
    g.add_edge("a", "c")
    g.add_edge(["b", "c"], "d")
    g.add_edge("d", mod.END)
    return g


def _updates(g) -> list:
    out = []
    for ev in g.stream({"log": []}, stream_mode="updates"):
        for node, upd in ev.items():
            out.append({node: list(upd.keys())})
    return out


def _values(g) -> list:
    return [list(snap.keys()) for snap in g.stream({"log": []}, stream_mode="values")]


def _tasks(g) -> list:
    out = []
    for ev in g.stream({"log": []}, stream_mode="tasks"):
        kind = "task" if "triggers" in ev else "result"
        out.append({"kind": kind, "name": ev.get("name")})
    return out


def _debug(g) -> list:
    out = []
    for ev in g.stream({"log": []}, stream_mode="debug"):
        out.append({"type": ev.get("type"), "step": ev.get("step"),
                    "name": ev.get("payload", {}).get("name")})
    return out


def _custom(g) -> list:
    return [ev for ev in g.stream({"log": []}, stream_mode="custom")]


def main() -> None:
    from mini_langgraph.config import get_stream_writer

    section("1. mini：updates 流（每个任务一条 {节点: 写入字段}）")
    g = _build(mini, get_stream_writer)
    c = g.compile()
    mu = _updates(c)
    kv("mini updates 条数", len(mu))
    kv("mini updates", dumps(mu))

    section("2. mini：values 流（逐超步状态快照）")
    mv = _values(c)
    kv("mini values 条数", len(mv))
    kv("mini values", dumps(mv))

    section("3. mini：custom 流（节点内 get_stream_writer 写进度）")
    mc = _custom(c)
    kv("mini custom 条数", len(mc))
    kv("mini custom", dumps(mc))

    section("4. mini：tasks 事件（派发 task / 结果 result 两条）与 debug 事件（type/step/name）")
    mt = _tasks(c)
    kv("mini tasks 条数", len(mt))
    kv("mini tasks", dumps(mt))
    cd = g.compile(debug=True)
    md = _debug(cd)
    kv("mini debug 条数", len(md))
    kv("mini debug", dumps(md))

    section("5. mini：组合模式 ['updates','values'] 返回 (mode, chunk) 元组流")
    ml = [(mode, list(chunk.keys()) if isinstance(chunk, dict) else type(chunk).__name__)
          for mode, chunk in c.stream({"log": []}, stream_mode=["updates", "values"])]
    kv("mini list 条数", len(ml))
    kv("mini list", dumps(ml))

    section("6. 边界：mini 不支持 stream_mode='messages'（需要流式聊天模型）")
    try:
        list(c.stream({"log": []}, stream_mode="messages"))
        kv("mini messages", "未报错")
    except Exception as exc:  # noqa: BLE001
        kv("mini messages", f"{type(exc).__name__}: {str(exc).splitlines()[0][:90]}")

    section("7. 真实 langgraph 对照：updates/values 条数与 tasks 名称序列对齐")
    if real_available():
        try:
            from langgraph.config import get_stream_writer as real_writer
            mod = real_ns()
            rg = _build(mod, real_writer)
            rc = rg.compile()
            ru = _updates(rc)
            rv = _values(rc)
            rt = _tasks(rc)
            rl = [(mode, list(chunk.keys()) if isinstance(chunk, dict) else type(chunk).__name__)
                  for mode, chunk in rc.stream({"log": []}, stream_mode=["updates", "values"])]
            kv("real updates 条数", len(ru))
            kv("real values 条数", len(rv))
            kv("real tasks", dumps(rt))
            kv("real list 条数", len(rl))
            kv("same list 条数", len(rl) == len(ml))
            kv("same updates 条数", len(ru) == len(mu))
            kv("same values 条数", len(rv) == len(mv))
            kv("same tasks 名称序列", [t["name"] for t in rt] == [t["name"] for t in mt])
            rcd = rg.compile(debug=True)
            # real langgraph 在 debug=True 时会把 updates/values 额外打印到控制台；
            # 这部分属于调试噪声，快照只保留 debug 事件类型序列，故临时屏蔽 stdout。
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rd = _debug(rcd)
            kv("real debug 类型序列", [e["type"] for e in rd])
            kv("mini debug 类型序列", [e["type"] for e in md])
            kv("same debug 类型序列", [e["type"] for e in rd] == [e["type"] for e in md])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")


if __name__ == "__main__":
    main()
