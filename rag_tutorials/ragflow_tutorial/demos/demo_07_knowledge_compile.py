# -*- coding: utf-8 -*-
"""第 7 章 知识编译：文档级编译（summary/keywords/doc_id）与知识库级编译（wiki/graph/tree/stats）。

演示 ``KnowledgeCompiler.compile_document`` 产出单文档摘要与关键词，再用
``compile(doc_compiles, chunks, kb_id)`` 汇总出 ``KbCompile``：wiki 条目、实体关系图、
RAPTOR 层级摘要树与统计快照。

真实锚点：internal/ingestion/component/knowledge_compiler/component.go: KnowledgeCompilerComponent（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import KnowledgeCompiler, parse_document  # noqa: E402


def main() -> None:
    fx = S.build_fixture()
    compiler = KnowledgeCompiler()

    # ── 1. 文档级编译：逐篇产出 summary / keywords / doc_id ──────────────
    print(S.section("文档级编译 compile_document"))
    doc_compiles = []
    for key in S.corpus_names():
        chunks = fx.chunks_of(key)
        parsed = parse_document(chunks[0].content)
        doc_compile = compiler.compile_document(parsed, chunks)
        doc_compiles.append(doc_compile)
        print(S.kv(key, doc_compile))

    # ── 2. 知识库级编译：wiki 条目 + 图索引 + 摘要树 + 统计 ───────────────
    print(S.section("知识库级编译 compile -> KbCompile"))
    kb_compile = compiler.compile(doc_compiles, fx.chunks, fx.kb.id)

    print(S.section("wiki 条目"))
    for entry in kb_compile.wiki:
        print(S.kv(entry["title"][:20], {"chunk_ids": entry["chunk_ids"], "content": entry["content"]}))

    print(S.section("图索引统计 graph.stats()"))
    print(S.kv("graph.stats", kb_compile.graph.stats()))

    print(S.section("摘要树统计 tree.stats()"))
    print(S.kv("tree.stats", kb_compile.tree.stats()))

    print(S.section("编译产物汇总 stats"))
    print(S.kv("kb_compile.stats", kb_compile.stats))

    # ── 3. 交叉核对：wiki 条目数 == 文档数，树叶子节点 == 源分块数 ───────
    wiki_count = len(kb_compile.wiki)
    leaf_ids = [node["id"] for node in kb_compile.tree.levels[0]]
    print(S.section("交叉核对"))
    print(S.kv("wiki_entries", wiki_count))
    print(S.kv("tree_leaves", leaf_ids))
    print(S.kv("leaf_match_chunks", leaf_ids == [c.id for c in fx.chunks]))


if __name__ == "__main__":
    main()
