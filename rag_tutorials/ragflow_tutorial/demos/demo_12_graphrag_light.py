# -*- coding: utf-8 -*-
"""第 12 章 GraphRAG 与 Light：实体关系抽取、图索引邻接、local/global 检索与统计。

演示 ``extract_entities`` / ``extract_relations`` 在 6 篇成本工程语料上的规则抽取结果；
``GraphIndex.add_entity/add_relation`` 建图后，``neighbors`` 按跳数扩展、``local_search``
返回实体邻域与分块、``global_search`` 按 query 词覆盖返回社区摘要，``stats`` 给图规模。

真实锚点：internal/agentic_rag/compiled_knowledge.go: compiledKnowledgeTools（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import GraphIndex, extract_entities, extract_relations  # noqa: E402


def main() -> None:
    fx = S.build_fixture()

    # ── 1. 规则抽取：逐篇实体与三元组 ───────────────────────────────────
    print(S.section("实体与关系抽取"))
    per_doc = {}
    for key in S.corpus_names():
        text = fx.chunks_of(key)[0].content
        per_doc[key] = {"entities": extract_entities(text), "relations": extract_relations(text)}
    for key, info in per_doc.items():
        print(S.kv(key, info))

    # ── 2. 建图：抽取结果入 GraphIndex ──────────────────────────────────
    graph = GraphIndex()
    for chunk in fx.chunks:
        for entity in extract_entities(chunk.content):
            graph.add_entity(entity, chunk.id)
        for src, rel, dst in extract_relations(chunk.content):
            graph.add_relation(src, rel, dst, chunk.id)

    # 绕行：mini 规则抽取的三元组数量少且端点是长片段，这里补一条确定性链路，
    # 用于演示 hops=1/2 的邻接扩展语义（真实侧由 LLM 实体链接完成）。
    graph.add_relation("线束", "上涨", "铜价", "chunk-0001")
    graph.add_relation("铜价", "导致", "成本预测", "chunk-0005")

    print(S.section("图索引实体与三元组"))
    print(S.kv("entities", graph.entities()))
    print(S.kv("relations", graph.relations()))

    # ── 3. 邻接扩展：hops 1 / 2 ────────────────────────────────────────
    print(S.section("neighbors 跳数扩展"))
    print(S.kv("线束_hops1", graph.neighbors("线束", hops=1)))
    print(S.kv("线束_hops2", graph.neighbors("线束", hops=2)))

    # ── 4. local / global 检索 ──────────────────────────────────────────
    print(S.section("local_search 实体邻域"))
    local = graph.local_search("线束", hops=2)
    print(S.kv("local", local))

    print(S.section("global_search 社区摘要"))
    communities = graph.global_search("铜价 成本 预测", top_k=3)
    print(S.kv("global", [{"community": c["community"], "summary": c["summary"],
                            "entities": c["entities"]} for c in communities]))

    print(S.section("graph.stats()"))
    print(S.kv("stats", graph.stats()))


if __name__ == "__main__":
    main()
