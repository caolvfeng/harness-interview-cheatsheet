# -*- coding: utf-8 -*-
r"""demo_24_observability_trace.py —— 第 24 章 可观测：debug/tasks 流、节点元数据、检查点账本与模型调用账本。

compile(debug=True) 后从 debug / tasks 两个流抽取节点名序列；add_node 携带 owner 元数据；
get_state_history 回放 step/source/next；ScriptedModel.seen 记录每次模型调用的消息条数与
字符数，最后汇总 trace 摘要（节点数 / 事件数 / 模型调用次数）。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_24
"""
import warnings
warnings.filterwarnings("ignore")
import contextlib
import io
import operator
from typing import Annotated, TypedDict

from _support import ScriptedModel, kv, real_available, real_ns, section

def _quiet():
    """真实侧 debug=True 会向 stdout 打印逐通道快照，运行期静默丢弃。"""
    return contextlib.redirect_stdout(io.StringIO())

def _build(mod, messages_mod, model):
    class ObsState(TypedDict):
        answer: str
        notes: Annotated[list, operator.add]

    def review(state: dict) -> dict:
        reply = model.invoke([messages_mod.HumanMessage(content="给出线束成本结论")])
        return {"answer": reply.content, "notes": ["review 节点调用模型"]}

    def check(state: dict) -> dict:
        return {"notes": ["check 节点复核"]}

    g = mod.StateGraph(ObsState)
    g.add_node("review", review, metadata={"owner": "成本工程部"})
    g.add_node("check", check, metadata={"owner": "成本工程部"})
    g.add_edge(mod.START, "review")
    g.add_edge("review", "check")
    g.add_edge("check", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver(), debug=True)

def _cfg(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}

def _debug_events(graph, thread_id: str) -> list[dict]:
    events = []
    for ev in graph.stream({"answer": "", "notes": []}, config=_cfg(thread_id), stream_mode="debug"):
        events.append({"type": ev["type"], "step": ev["step"], "name": ev["payload"].get("name")})
    return events

def _task_events(graph, thread_id: str) -> list[dict]:
    events = []
    for ev in graph.stream({"answer": "", "notes": []}, config=_cfg(thread_id), stream_mode="tasks"):
        phase = "end" if "result" in ev else "start"
        events.append({"phase": phase, "name": ev["name"]})
    return events

def _history(graph, thread_id: str) -> list[dict]:
    cfg = _cfg(thread_id)
    ledger = []
    for snap in graph.get_state_history(cfg):
        md = snap.metadata or {}
        ledger.append({"step": md.get("step"), "source": md.get("source"),
                       "next": list(snap.next)})
    return ledger

def _model_ledger(model) -> dict:
    calls = []
    for msgs in model.seen:
        calls.append({"messages": len(msgs), "chars": sum(len(str(m.content)) for m in msgs)})
    return {"calls": len(model.seen), "per_call": calls}

def main() -> None:
    import mini_langgraph as mini
    from mini_langgraph import messages as mini_messages

    section("1. debug 流事件序列（mini）")
    mini_model = ScriptedModel([mini_messages.AIMessage(content="铜价涨 10% 时线束涨 4%–6%")])
    mini_graph_debug = _build(mini, mini_messages, mini_model)
    mini_graph_tasks = _build(mini, mini_messages, mini_model)
    mini_debug = _debug_events(mini_graph_debug, "demo24-t1")
    kv("mini debug", mini_debug)

    section("2. tasks 流 start/end 序列（mini）")
    mini_tasks = _task_events(mini_graph_tasks, "demo24-t2")
    kv("mini tasks", mini_tasks)

    section("3. 节点元数据（mini）")
    kv("mini metadata", {n: spec.metadata for n, spec in mini_graph_debug.nodes.items()})

    section("4. 检查点账本：step / source / next（mini）")
    mini_history = _history(mini_graph_debug, "demo24-t1")
    kv("mini history", mini_history)

    section("5. 模型调用账本与 trace 摘要（mini）")
    kv("mini model", _model_ledger(mini_model))
    node_count = len(mini_graph_debug.nodes)
    kv("mini summary", {"nodes": node_count, "debug_events": len(mini_debug),
                        "model_calls": mini_model.calls})

    section("6. 真实 langgraph 对照")
    if real_available():
        mod = real_ns()
        try:
            from langchain_core import messages as real_messages
            real_model = ScriptedModel([real_messages.AIMessage(content="铜价涨 10% 时线束涨 4%–6%")])
            real_graph_debug = _build(mod, real_messages, real_model)
            real_graph_tasks = _build(mod, real_messages, real_model)
            with _quiet():
                real_debug = _debug_events(real_graph_debug, "demo24-t1")
                real_tasks = _task_events(real_graph_tasks, "demo24-t2")
            kv("real debug", real_debug)
            kv("real tasks", real_tasks)
            kv("real history", _history(real_graph_debug, "demo24-t1"))
            kv("real model", _model_ledger(real_model))
            mini_names = [e["name"] for e in mini_debug if e["name"]]
            real_names = [e["name"] for e in real_debug if e["name"]]
            kv("same debug names", mini_names == real_names)
            kv("same task names", [e["name"] for e in mini_tasks] == [e["name"] for e in real_tasks])
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")

if __name__ == "__main__":
    main()
