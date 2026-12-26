# -*- coding: utf-8 -*-
"""第零篇 0.4 一份制度文档进入后的三种去向 —— 单篇《差旅费报销制度》走完
docreader → chunker → embedding → index 后，分别进入：
  1) RAG 问答：带 ``chunk://`` 句柄引用回答；
  2) ReAct Agent：一轮 kb_search 工具调用后收口；
  3) Wiki 生成：实体/概念抽成互链页面与图谱。

真实锚点：
- RAG 编排：``internal/application/service/session_knowledge_qa.go#L25-L80``；
- Agent 循环：``internal/agent/engine.go#L545-L555``；
- Wiki 页面：``internal/types/wiki_page.go#L136-L167``。
mini 模块：mini_weknora/{dialog,agent,wiki,retrieval}.py。
本案例离线确定性运行：无随机、无时间、集合先排序。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    ReActAgent,
    Tool,
    ToolRegistry,
    WikiBuilder,
)


def main() -> None:
    # 只取第一篇制度文档搭最小知识库，避免三种去向被其他文档干扰。
    items = [next(x for x in S.POLICY_CORPUS if x["key"] == "travel_expense")]
    fx = S.build_fixture(items=items)
    rag = S.make_rag_service(fx.store, fx.index, fx.embedder)

    print(S.section("0.4.1 摄取：单篇制度文档入索引"))
    print(S.kv("knowledge", {"id": fx.docs["travel_expense"].id, "name": fx.docs["travel_expense"].name}))
    print(S.kv("index_stats", fx.index.stats()))

    # 去向一：RAG 带句柄引用回答
    sess = rag.create_session(fx.tenant.id, fx.contributor.id, [fx.kb.id], "制度咨询")
    result = rag.ask(fx.tenant.id, sess.id, "住宿费标准是多少")
    print(S.section("0.4.2 去向一：RAG 问答（带 chunk:// 句柄引用）"))
    print(S.kv("answer", result["answer"]))
    print(S.kv("refused", result["refused"]))
    print(S.kv("citations", result["citations"]))

    # 去向二：ReAct Agent 一轮工具调用
    def kb_search(query: str) -> str:
        hits = rag.index.search_keyword(query, top_k=2)
        return "；".join(h["text"].splitlines()[0] for h in hits)

    tools = ToolRegistry()
    tools.register(Tool("kb_search", "检索知识库",
                        {"properties": {"query": {"type": "string"}}, "required": ["query"]},
                        kb_search))
    agent = ReActAgent(tools, max_steps=4)
    run = agent.run("在知识库查询住宿费标准")
    print(S.section("0.4.3 去向二：ReAct Agent（一轮工具调用后收口）"))
    print(S.kv("status", run.status))
    print(S.kv("used_tools", run.used_tools))
    print(S.kv("steps", [
        {"thought": st.thought, "action": st.action, "observation": st.observation}
        for st in run.steps
    ]))

    # 去向三：Wiki 页面 + 图谱
    wiki = WikiBuilder(fx.store).build_wiki(fx.tenant.id, fx.kb.id)
    print(S.section("0.4.4 去向三：Wiki 生成（互链页面 + 图谱）"))
    print(S.kv("page_count", len(wiki["pages"])))
    print(S.kv("toc", wiki["toc"]))
    print(S.kv("graph_nodes", wiki["graph"]["nodes"]))
    print(S.kv("graph_edges", wiki["graph"]["edges"]))


if __name__ == "__main__":
    main()
