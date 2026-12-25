"""4. 检查点：checkpoint 历史、从中间恢复与跨线程 fork。

StateGraph（prepare -> work -> finish）配 InMemoryCheckpointer：
- 首次 invoke 落全量历史；
- 取中间 checkpoint 的 checkpoint_id，invoke(None) 从该节点恢复；
- checkpointer.fork 到新线程，继承状态后继续执行到终点；
- 展示历史关键字段、恢复后状态、forked checkpoint 元数据与最终状态。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import END, START, InMemoryCheckpointer, StateGraph


def main() -> None:
    checkpointer = InMemoryCheckpointer()
    graph = StateGraph({"step": None, "log": None})

    def prepare(state: dict) -> dict:
        return {"step": "prepared", "log": [*state.get("log", []), "prepare"]}

    def work(state: dict) -> dict:
        return {"step": "worked", "log": [*state.get("log", []), "work"]}

    def finalize(state: dict) -> dict:
        return {"step": "done", "log": [*state.get("log", []), "finish"]}

    graph.add_node("prepare", prepare)
    graph.add_node("work", work)
    graph.add_node("finish", finalize)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "work")
    graph.add_edge("work", "finish")
    graph.add_edge("finish", END)
    compiled = graph.compile(checkpointer=checkpointer)

    thread = "t-resume"
    compiled.invoke({"log": []}, {"configurable": {"thread_id": thread}})
    history = checkpointer.history(thread)
    history_public = [
        {
            "checkpoint_id": cp.checkpoint_id,
            "step": cp.step,
            "next": cp.next,
            "status": cp.status,
        }
        for cp in history
    ]

    stage("从中间 checkpoint 恢复")
    mid = history[1]  # prepare 之后、work 之前
    resumed = compiled.invoke(
        None,
        {"configurable": {"thread_id": thread, "checkpoint_id": mid.checkpoint_id}},
    )
    resumed_state = {"step": resumed["step"], "log": resumed["log"]}

    stage("fork 到新线程并继续执行")
    forked = checkpointer.fork(thread, history[1].checkpoint_id, "t-fork")
    fork_final = compiled.invoke(None, {"configurable": {"thread_id": "t-fork"}})

    finish(
        "demo_04_checkpoint_resume",
        {
            "history": history_public,
            "resumed_state": resumed_state,
            "forked_checkpoint": {
                "checkpoint_id": forked.checkpoint_id,
                "parent_id": forked.parent_id,
                "next": forked.next,
                "metadata": forked.metadata,
            },
            "final_state": {"step": fork_final["step"], "log": fork_final["log"]},
        },
    )


if __name__ == "__main__":
    main()
