# -*- coding: utf-8 -*-
"""knowledge.py：实体关系抽取、GraphIndex、SummaryTree、KnowledgeCompiler 编译产物。"""
import unittest

from mini_ragflow import (
    GraphIndex,
    KbCompile,
    KnowledgeCompiler,
    SummaryTree,
    extract_entities,
    extract_relations,
)
from mini_ragflow.entities import Chunk


def _chunks(n: int, doc_id: str = "doc-0001", kb_id: str = "kb-0001") -> list[Chunk]:
    return [
        Chunk(
            id=f"chunk-{i:04d}", doc_id=doc_id, kb_id=kb_id,
            content=f"第{i}段关于线束报价与铜价成本的说明",
            doc_name="d1.pdf", page_num=1, tokens=10,
        )
        for i in range(n)
    ]


class TestExtractEntities(unittest.TestCase):
    def test_lexicon_hit(self):
        entities = extract_entities("线束是核心部件，铜价波动影响成本")
        self.assertIn("线束", entities)
        self.assertIn("铜价", entities)

    def test_x_shi_y_subject(self):
        entities = extract_entities("碳酸锂是电池原材料")
        self.assertIn("碳酸锂", entities)

    def test_sorted_dedup(self):
        entities = extract_entities("端子 端子 压接 压接")
        self.assertEqual(entities, sorted(set(entities)))
        self.assertEqual(len(entities), len(set(entities)))


class TestExtractRelations(unittest.TestCase):
    def test_rule_verb_triple(self):
        relations = extract_relations("铜价上涨带动线束成本。")
        self.assertIn(("铜价", "上涨", "带动线束成本"), relations)

    def test_relation_sorted(self):
        relations = extract_relations(
            "线束包括端子。端子匹配压接工艺。"
        )
        self.assertEqual(relations, sorted(relations))
        self.assertEqual(len(relations), 2)


class TestGraphIndex(unittest.TestCase):
    def setUp(self):
        self.g = GraphIndex()
        self.g.add_relation("铜价", "上涨", "线束", "c1")
        self.g.add_relation("线束", "包括", "端子", "c1")
        self.g.add_relation("端子", "匹配", "压接", "c1")

    def test_add_entity_entities(self):
        self.g.add_entity("供应商", "c2")
        self.assertIn("供应商", self.g.entities())

    def test_add_relation_records_both_sides(self):
        entities = self.g.entities()
        for name in ("铜价", "线束", "端子", "压接"):
            self.assertIn(name, entities)
        self.assertEqual(len(self.g.relations()), 3)

    def test_neighbors_hops_one(self):
        self.assertEqual(self.g.neighbors("铜价", hops=1), ["线束"])

    def test_neighbors_hops_two(self):
        self.assertEqual(self.g.neighbors("铜价", hops=2), ["端子", "线束"])

    def test_local_search_keys(self):
        local = self.g.local_search("铜价")
        self.assertEqual(set(local.keys()), {"entity", "neighbors", "chunks"})
        self.assertEqual(local["entity"], "铜价")
        self.assertEqual(local["chunks"], ["c1"])

    def test_global_search_structure(self):
        communities = self.g.global_search("线束", top_k=2)
        self.assertIsInstance(communities, list)
        self.assertGreaterEqual(len(communities), 1)
        first = communities[0]
        self.assertEqual(
            set(first.keys()), {"community", "summary", "entities"}
        )
        self.assertIsInstance(first["entities"], list)

    def test_stats(self):
        stats = self.g.stats()
        self.assertEqual(stats["entities"], 4)
        self.assertEqual(stats["relations"], 3)
        self.assertGreaterEqual(stats["edges"], 1)


class TestSummaryTree(unittest.TestCase):
    def setUp(self):
        self.tree = SummaryTree().build(_chunks(6), cluster_size=3)

    def test_build_levels_count(self):
        self.assertEqual(len(self.tree.levels), 3)

    def test_level_node_counts(self):
        self.assertEqual([len(level) for level in self.tree.levels], [6, 2, 1])

    def test_search_result_keys(self):
        hits = self.tree.search("线束", top_k=3)
        self.assertTrue(hits)
        self.assertEqual(set(hits[0].keys()), {"level", "node", "sources"})

    def test_sources_backtrack_to_chunk_ids(self):
        hits = self.tree.search("铜价", top_k=3)
        sources = set()
        for hit in hits:
            sources.update(hit["sources"])
        self.assertIn("chunk-0000", sources)

    def test_stats(self):
        stats = self.tree.stats()
        self.assertEqual(stats["levels"], 3)
        self.assertEqual(stats["nodes"], [6, 2, 1])


class TestKnowledgeCompiler(unittest.TestCase):
    def setUp(self):
        self.chunks = _chunks(4)
        self.compiler = KnowledgeCompiler()
        self.doc_compile = self.compiler.compile_document(None, self.chunks)

    def test_compile_document_keys(self):
        self.assertEqual(
            set(self.doc_compile.keys()), {"summary", "keywords", "doc_id"}
        )

    def test_compile_document_doc_id(self):
        self.assertEqual(self.doc_compile["doc_id"], "doc-0001")
        self.assertIsInstance(self.doc_compile["keywords"], list)

    def test_compile_returns_kb_compile(self):
        kb = self.compiler.compile([self.doc_compile], self.chunks, "kb-0001")
        self.assertIsInstance(kb, KbCompile)

    def test_compile_product_parts_present(self):
        kb = self.compiler.compile([self.doc_compile], self.chunks, "kb-0001")
        self.assertIsInstance(kb.wiki, list)
        self.assertIsInstance(kb.graph, GraphIndex)
        self.assertIsInstance(kb.tree, SummaryTree)
        self.assertIsInstance(kb.stats, dict)

    def test_compile_stats_keys(self):
        kb = self.compiler.compile([self.doc_compile], self.chunks, "kb-0001")
        self.assertEqual(
            set(kb.stats.keys()), {"kb_id", "wiki_entries", "graph", "tree"}
        )
        self.assertEqual(kb.stats["kb_id"], "kb-0001")
        self.assertEqual(kb.stats["wiki_entries"], 1)

    def test_wiki_entry_structure(self):
        kb = self.compiler.compile([self.doc_compile], self.chunks, "kb-0001")
        entry = kb.wiki[0]
        self.assertEqual(
            set(entry.keys()), {"title", "content", "chunk_ids"}
        )
        self.assertEqual(len(entry["chunk_ids"]), 4)


if __name__ == "__main__":
    unittest.main()
