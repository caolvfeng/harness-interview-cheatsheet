# -*- coding: utf-8 -*-
"""第 15 章 三模式共用底座 —— 同一套检索/引用函数（retrieve、answer_with_evidence、
format_citations）驱动 RAG / Agent / Wiki 三种编排，对比三者调用轨迹与差异。

真实锚点：
- 知识底座接口：``internal/types/interfaces/knowledgebase.go#L97-L116``；
- 检索共用入口：``internal/application/service/chat_pipeline/search.go#L594-L602``；
- Agent 检索工具复用：``internal/agent/tools/search_knowledge.go#L267``；
- RAG 编排轨迹：``internal/application/service/session_knowledge_qa.go#L271-L337``。
mini 模块：mini_weknora/{retrieval,dialog,agent,wiki}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    ReActAgent,
    RetrievalConfig,
    Tool,
    ToolRegistry,
    WikiBuilder,
    answer_with_evidence,
    format_citations,
    retrieve,
    understand_query,
)


def main() -> None:
    fx = S.build_fixture()
    model = S.make_scripted_model()
    config = RetrievalConfig(top_k=5)
    question = "审批权限如何划分"

    print(S.section("15.1 共用底座：一次检索，三份证据视图"))
    plan = understand_query(question, [])
    hits = retrieve(fx.index, fx.embedder, plan, config)
    citations = format_citations(hits)
    print(S.kv("shared_hits", S.hits_brief(hits)))
    print(S.kv("shared_citations", citations))

    print(S.section("15.2 模式一 RAG：answer_with_evidence 直接收口"))
    rag_result = answer_with_evidence(model, question, hits, config)
    print(S.kv("trajectory", ["understand_query", "retrieve", "format_citations", "answer_with_evidence"]))
    print(S.kv("answer", rag_result["answer"]))
    print(S.kv("used_chunks", rag_result["used_chunks"]))

    print(S.section("15.3 模式二 Agent：检索封装为工具，ReAct 循环调用"))
    def kb_search(query: str) -> str:
        sub = retrieve(fx.index, fx.embedder, understand_query(query, []), config)
        return "；".join(h.text for h in sub)

    tools = ToolRegistry()
    tools.register(Tool("kb_search", "检索知识库",
                        {"properties": {"query": {"type": "string"}}, "required": ["query"]},
                        kb_search))
    agent = ReActAgent(tools, max_steps=4)
    run = agent.run(f"在知识库查询{question}")
    print(S.kv("trajectory", ["brain.decide", "tool.kb_search", "retrieve", "observation", "收口"]))
    print(S.kv("status", run.status))
    print(S.kv("used_tools", run.used_tools))
    print(S.kv("steps", [{"action": st.action, "observation": st.observation} for st in run.steps]))

    print(S.section("15.4 模式三 Wiki：同一批 chunk 抽取实体/关系成页面"))
    wiki = WikiBuilder(fx.store).build_wiki(fx.tenant.id, fx.kb.id)
    print(S.kv("trajectory", ["list_chunks", "实体/共现抽取", "build pages", "graph"]))
    print(S.kv("page_count", len(wiki["pages"])))
    print(S.kv("edge_count", len(wiki["graph"]["edges"])))

    print(S.section("15.5 三模式差异对照"))
    comparison = [
        {"mode": "RAG", "orchestration": "检索→引用→一次生成", "evidence": len(hits),
         "diff": "历史会话上下文进 prompt，无工具循环"},
        {"mode": "Agent", "orchestration": "Thought/Action/Observation 循环", "evidence": len(run.used_tools),
         "diff": "检索是可组合工具，可接 web_search/MCP/沙箱"},
        {"mode": "Wiki", "orchestration": "批量 chunk → 实体/关系 → 页面", "evidence": len(fx.chunks),
         "diff": "产出可检索页面与图谱，不做即时问答"},
    ]
    for row in comparison:
        print(S.kv("row", row))


if __name__ == "__main__":
    main()
