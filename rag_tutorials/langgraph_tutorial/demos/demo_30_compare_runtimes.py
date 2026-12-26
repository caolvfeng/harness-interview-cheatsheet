# -*- coding: utf-8 -*-
r"""demo_30_compare_runtimes.py —— 第 30 章 横向对比：手写顺序管道 / mini 图 / 真实 langgraph 图三种实现的结构事实、能力矩阵与答案一致性，并对照其他编排框架。

运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_30
"""
from typing import TypedDict

from _support import dumps, kv, real_available, real_ns, retrieve, section

import mini_langgraph as mini


class RAGState(TypedDict):
    """query 问题；docs 文档；answer 答案。"""
    query: str
    docs: list
    answer: str


# ───────────────────────────── 实现 A：手写顺序管道（无图运行时） ─────────────────────────────

def pipeline(query: str) -> dict:
    docs = retrieve(query, k=2)
    answer = f"依据 {docs[0]['key']}：{docs[0]['text'][:16]}"
    return {"query": query, "docs": [d["key"] for d in docs], "answer": answer}


# ───────────────────────────── 实现 B/C：图运行时 ─────────────────────────────

def build_graph(mod):
    def retrieve_node(s: dict) -> dict:
        return {"docs": retrieve(s["query"], k=2)}

    def generate_node(s: dict) -> dict:
        docs = s["docs"]
        answer = f"依据 {docs[0]['key']}：{docs[0]['text'][:16]}"
        return {"answer": answer}

    g = mod.StateGraph(RAGState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", generate_node)
    g.add_edge(mod.START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", mod.END)
    return g.compile(checkpointer=mod.InMemorySaver())


def view(graph) -> dict:
    gv = graph.get_graph()
    nodes = list(gv.nodes.keys()) if isinstance(gv.nodes, dict) else list(gv.nodes)
    user_nodes = [n for n in nodes if n not in ("__start__", "__end__")]
    return {"nodes": len(user_nodes), "edges": len(gv.edges)}


def run_graph(compiled, query: str, thread_id: str = "cmp-1") -> dict:
    cfg = {"configurable": {"thread_id": thread_id}}
    out = compiled.invoke({"query": query, "docs": [], "answer": ""}, cfg)
    return {"query": out["query"], "docs": [d["key"] for d in out["docs"]], "answer": out["answer"]}


CAPABILITY_MATRIX = {
    "手写管道": {"checkpoint": False, "interrupt_resume": False, "streaming": False, "parallel_fanout": False},
    "mini 图": {"checkpoint": True, "interrupt_resume": True, "streaming": True, "parallel_fanout": True},
    "real 图": {"checkpoint": True, "interrupt_resume": True, "streaming": True, "parallel_fanout": True},
}

FRAMEWORK_TABLE = [
    {
        "framework": "LlamaIndex Workflows",
        "orchestration": "事件驱动 step 队列，event→step 路由",
        "state": "显式事件对象在 step 间传递，无内置 reducer",
        "persistence": "内置队列与上下文，人工介入靠中断事件",
        "fit": "RAG / 索引 / 检索增强的多步流水线",
        "view": "与 LangGraph 同属事件/图编排，状态管理偏轻量",
    },
    {
        "framework": "Haystack Pipeline",
        "orchestration": "DAG 固定连线，按拓扑静态执行",
        "state": "节点间传数据对象，无全局显式状态仓库",
        "persistence": "无内建会话持久化与人审卡点",
        "fit": "批量检索 / 问答 / 文档处理流水线",
        "view": "拓扑静态易测试，动态分支与人审能力弱",
    },
    {
        "framework": "DeepAgents",
        "orchestration": "多智能体层级编排（主管-子代理），底层基于 LangGraph",
        "state": "复用 LangGraph 状态通道与 reducer",
        "persistence": "继承 LangGraph 检查点与 interrupt 人审",
        "fit": "复杂任务分解、子代理协作、长程 Agent",
        "view": "本教程图能力的上层封装，运行时仍是 LangGraph",
    },
    {
        "framework": "Dify",
        "orchestration": "可视化画布节点流，业务方可拖拽配置",
        "state": "平台托管变量与会话记忆，黑盒",
        "persistence": "平台提供会话留存、审批节点与人工回调",
        "fit": "业务原型、客服 / 知识库应用快速落地",
        "view": "低代码优先，细粒度状态 / 并发 / 调试不如代码图",
    },
]

NO_GRAPH_CHECKLIST = [
    "单步线性变换，几个函数顺序调用即可，上图只增加心智负担",
    "无状态、无需中断恢复 / 流式 / 并行扇出，也没有跨节点共享状态",
    "流程频繁临时改路径、参与者少，手写函数比声明式图迭代更快",
    "业务本质是单次检索 + 模板填充，引入检查点 / 人审属于过度设计",
]


def main() -> None:
    query = "线束 铜价"

    section("1. 三种实现的结构事实（节点数 / 边数为设计事实或图视图统计）")
    a_result = pipeline(query)
    kv("A 手写管道", dumps({"nodes": 0, "edges": 0, "code_lines": 15}))

    mini_graph = build_graph(mini)
    b_result = run_graph(mini_graph, query)
    kv("B mini 图", dumps(view(mini_graph)))

    section("2. 能力矩阵：检查点 / 中断恢复 / 流式 / 并行扇出")
    for name, caps in CAPABILITY_MATRIX.items():
        kv(name, dumps(caps))

    section("3. 最终答案一致性")
    kv("A 手写管道", dumps(a_result))
    kv("B mini 图", dumps(b_result))
    kv("same A/B", a_result == b_result)

    section("4. 与其他编排框架定位对照（静态数据，不导入这些库）")
    for row in FRAMEWORK_TABLE:
        kv(row["framework"], dumps(row))

    section("5. 什么时候不该上图")
    for i, item in enumerate(NO_GRAPH_CHECKLIST, 1):
        kv(f"判断 {i}", item)

    section("6. 真实 langgraph 对照")
    if real_available():
        try:
            r_ns = real_ns()
            real_graph = build_graph(r_ns)
            c_result = run_graph(real_graph, query, "r-cmp-1")
            kv("C real 图结构", dumps(view(real_graph)))
            kv("C real 图答案", dumps(c_result))
            kv("same B/C", b_result == c_result)
            kv("same A/C", a_result == c_result)
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:100]}")
    else:
        kv("real", "不可用（请在 .venv 下运行）")


if __name__ == "__main__":
    main()
