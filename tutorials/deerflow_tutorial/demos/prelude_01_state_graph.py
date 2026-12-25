"""0.2 最小内核：StateGraph 节点 / 条件边 / 循环、消息 reducer 与 checkpointer。

对应 LangGraph 核心语义：状态 schema 与 reducer、条件路由、super-step 落 checkpoint、
历史查询。本 demo 构建 planner -> worker -> planner 的两轮循环，并独立演示 add_messages
的同 id 覆盖 / 新 id 追加语义。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import END, START, HumanMessage, InMemoryCheckpointer, StateGraph, add_messages
from mini_deerflow.messages import AIMessage


def main() -> None:
    stage("构建 planner -> worker 循环图（2 轮后结束）")
    checkpointer = InMemoryCheckpointer()
    node_sequence: list[str] = []

    graph = StateGraph({"messages": add_messages, "round": None})

    def planner(state: dict) -> dict:
        node_sequence.append("planner")
        new_round = state.get("round", 0) + 1
        return {
            "round": new_round,
            "messages": [
                HumanMessage(
                    id=f"plan-{new_round}",
                    content=f"第 {new_round} 轮规划要点",
                    name="planner",
                )
            ],
        }

    def worker(state: dict) -> dict:
        node_sequence.append("worker")
        return {
            "messages": [
                AIMessage(
                    id=f"work-{state['round']}",
                    content=f"执行第 {state['round']} 轮任务",
                    name="worker",
                )
            ]
        }

    def route_after_worker(state: dict) -> str:
        return "planner" if state.get("round", 0) < 2 else END

    graph.add_node("planner", planner)
    graph.add_node("worker", worker)
    graph.add_edge(START, "planner")
    graph.add_edge("planner", "worker")
    graph.add_conditional_edges("worker", route_after_worker, {"planner": "planner", END: END})
    compiled = graph.compile(checkpointer=checkpointer)

    stage("invoke 初始状态并观察历史 checkpoint")
    final = compiled.invoke(
        {"round": 0, "messages": []},
        {"configurable": {"thread_id": "t-prelude-01"}},
    )
    history = compiled.get_state_history({"configurable": {"thread_id": "t-prelude-01"}})

    stage("消息 reducer：同 id 覆盖、新 id 追加")
    left = [
        HumanMessage(id="m1", content="原始第一条"),
        HumanMessage(id="m2", content="原始第二条"),
    ]
    right = [
        HumanMessage(id="m1", content="覆盖后的第一条"),
        HumanMessage(id="m3", content="追加的第三条"),
    ]
    merged = add_messages(left, right)

    finish(
        "prelude_01_state_graph",
        {
            "node_sequence": node_sequence,
            "final_counter": final["round"],
            "message_ids": [m.id for m in merged],
            "message_contents": [m.content for m in merged],
            "checkpoint_count": len(history),
            "last_checkpoint_next": history[-1].next,
        },
    )


if __name__ == "__main__":
    main()
