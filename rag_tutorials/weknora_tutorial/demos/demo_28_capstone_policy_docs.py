# -*- coding: utf-8 -*-
"""第 28 章 综合案例 —— 6 篇制度文档 → 知识库 → Wiki 页面与图谱 → ReAct Agent →
IM 渠道，双租户隔离演示。

真实锚点：
- 知识库/文档/Wiki/会话领域模型：``internal/types/knowledgebase.go``、``wiki_page.go``；
- 检索与问答编排：``internal/application/service/session_knowledge_qa.go``；
- Agent 工具与 MCP：``internal/agent/tools/``、``internal/mcpserver/``；
- 渠道回链：``internal/im/``、``internal/web/api/routes_agent.go``。
mini 模块：mini_weknora 全链路。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    ChannelAdapter,
    ChannelRouter,
    MemoryStore,
    NotFoundError,
    ReActAgent,
    RetrievalConfig,
    Tool,
    ToolRegistry,
    WikiBuilder,
    understand_query,
    retrieve,
)


def _ingest_all(store: MemoryStore, tenant_id: str, kb_name: str, keys: list):
    index = S.make_index()
    embedder = S.make_embedder()
    kb = S.make_kb(store, tenant_id, kb_name, creator_id="")
    chunks = []
    docs = {}
    for key in keys:
        result = S.ingest_policy(store, kb, key, index=index, embedder=embedder)
        docs[key] = result["knowledge"]
        chunks.extend(result["chunks"])
    return kb, index, embedder, docs, chunks


def main() -> None:
    fx = S.make_store()

    print(S.section("28.1 租户 A：6 篇制度文档全链路摄取"))
    keys = [x["key"] for x in S.POLICY_CORPUS]
    kb_a, index_a, emb_a, docs_a, chunks_a = _ingest_all(
        fx.store, fx.tenant_a.id, "制度一部知识库", keys)
    print(S.kv("tenant_a", {"kb": kb_a.name, "docs": len(docs_a), "chunks": len(chunks_a)}))

    print(S.section("28.2 租户 A：Wiki 页面与图谱"))
    wiki = WikiBuilder(fx.store).build_wiki(fx.tenant_a.id, kb_a.id)
    print(S.kv("wiki", {"pages": len(wiki["pages"]), "edges": len(wiki["graph"]["edges"])}))

    print(S.section("28.3 租户 A：ReAct Agent 挂载知识库检索工具"))
    config = RetrievalConfig(top_k=5)

    def kb_search_a(query: str) -> str:
        hits = retrieve(index_a, emb_a, understand_query(query, []), config)
        return "；".join(h.text.splitlines()[0] for h in hits)

    registry = ToolRegistry()
    registry.register(Tool("kb_search", "检索制度知识库",
                            {"properties": {"query": {"type": "string"}}, "required": ["query"]},
                            kb_search_a))
    agent = ReActAgent(registry, max_steps=4)
    run = agent.run("在知识库查询审批权限")
    print(S.kv("agent", {"status": run.status, "tools": run.used_tools, "steps": len(run.steps)}))

    print(S.section("28.4 租户 A：渠道分发（企业微信卡片风格）"))
    rag = S.make_rag_service(fx.store, index_a, emb_a)
    router = ChannelRouter(rag, agent)
    router.register(ChannelAdapter("wecom", style="card"))
    reply = router.dispatch(fx.tenant_a.id, {"channel": "wecom", "open_id": "u-cap", "text": "审批权限如何划分"})
    print(S.kv("reply", reply["reply"]))

    print(S.section("28.5 租户 B：隔离知识库，不可见租户 A 文档"))
    kb_b, index_b, emb_b, docs_b, chunks_b = _ingest_all(
        fx.store, fx.tenant_b.id, "制度二部知识库", ["info_security"])
    print(S.kv("tenant_b", {"kb": kb_b.name, "docs": len(docs_b), "chunks": len(chunks_b)}))
    try:
        fx.store.get_kb(fx.tenant_b.id, kb_a.id)
    except NotFoundError as exc:
        print(S.kv("cross_tenant_blocked", {"type": type(exc).__name__, "message": str(exc)}))

    def kb_search_b(query: str) -> str:
        hits = retrieve(index_b, emb_b, understand_query(query, []), config)
        return "；".join(h.text.splitlines()[0] for h in hits)

    hits_b = retrieve(index_b, emb_b, understand_query("审批权限", []), config)
    print(S.kv("tenant_b_hits", S.hits_brief(hits_b)))


if __name__ == "__main__":
    main()
