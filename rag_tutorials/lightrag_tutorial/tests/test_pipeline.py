#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_pipeline.py —— 覆盖 LightRAGEngine 导入、删除一致性、统计快照与失败路径。

口径：
- 4 篇语料导入基线：documents 4 / chunks 4 / entities 13 / relations 11 / vectors 28；
- chunk id 为 ``chk-xxxx`` 全局递增；重复 doc_id ConflictError；删除不存在 NotFoundError；
- 被其他文档引用的实体 / 关系保留；删空后回到 0；失败路径 docstatus FAILED 且异常上抛。

全部离线，仅用 unittest 标准库；语料来自 ``demos/_support.py``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

import _support as S  # noqa: E402
from mini_lightrag import (  # noqa: E402
    Config,
    DocStatus,
    LLMRole,
    RoleLLM,
    ScriptedLLM,
    create_engine,
)
from mini_lightrag.errors import ConflictError, NotFoundError  # noqa: E402


class TestInsertBaseline(unittest.TestCase):
    """导入后的全库统计基线（gleaning=0，fix 1200/100）。"""

    def setUp(self) -> None:
        self.engine, self.stats = S.build_engine()

    def test_baseline_documents_and_chunks(self) -> None:
        stats = self.engine.astats()
        self.assertEqual(stats["documents"], 4)
        self.assertEqual(stats["chunks"], 4)

    def test_baseline_entities_relations(self) -> None:
        stats = self.engine.astats()
        self.assertEqual(stats["entities"], 13)
        self.assertEqual(stats["relations"], 11)

    def test_baseline_kv_counts(self) -> None:
        stats = self.engine.astats()
        self.assertEqual(stats["entity_kv"], 13)
        self.assertEqual(stats["relation_kv"], 11)

    def test_baseline_vector_count(self) -> None:
        self.assertEqual(self.engine.astats()["vectors"], 28)

    def test_baseline_graph_stats(self) -> None:
        graph = self.engine.astats()["graph"]
        self.assertEqual(graph, {"nodes": 13, "edges": 11, "described_nodes": 13})

    def test_baseline_docstatus_summary(self) -> None:
        summary = self.engine.astats()["docstatus"]
        self.assertEqual(summary, {"failed": 0, "pending": 0, "processed": 4, "processing": 0})

    def test_baseline_llm_cache_zero(self) -> None:
        self.assertEqual(self.engine.astats()["llm_cache"], {"hits": 0, "misses": 0, "size": 0})

    def test_ingest_stats_fields(self) -> None:
        self.assertEqual(
            (self.stats.documents, self.stats.chunks, self.stats.entities,
             self.stats.relations, self.stats.errors),
            (4, 4, 13, 11, 0),
        )


class TestChunkIds(unittest.TestCase):
    """片段编号全局递增、跨文档不重。"""

    def setUp(self) -> None:
        self.engine, _ = S.build_engine()

    def test_chunk_ids_format_and_increment(self) -> None:
        ids = [record["id"] for record in self.engine.chunk_kv.all().values()]
        self.assertEqual(ids, ["chk-0001", "chk-0002", "chk-0003", "chk-0004"])

    def test_chunk_order_per_document(self) -> None:
        records = self.engine.chunk_kv.all()
        orders = [record["content"] for record in records.values()]
        self.assertEqual(len(orders), 4)

    def test_chunk_doc_id_attached(self) -> None:
        records = self.engine.chunk_kv.all()
        for record in records.values():
            self.assertIn(record["doc_id"], {"doc-a", "doc-b", "doc-c", "doc-d"})


class TestConflictAndMissing(unittest.TestCase):
    """重复插入与删除不存在文档的错误口径。"""

    def setUp(self) -> None:
        self.engine, _ = S.build_engine()

    def test_duplicate_doc_id_conflict(self) -> None:
        with self.assertRaises(ConflictError) as ctx:
            self.engine.insert([{"doc_id": "doc-a", "text": "重复文本"}])
        self.assertEqual(str(ctx.exception), "document already exists: doc-a")

    def test_conflict_does_not_change_state(self) -> None:
        before = self.engine.astats()["documents"]
        try:
            self.engine.insert([{"doc_id": "doc-a", "text": "重复"}])
        except ConflictError:
            pass
        self.assertEqual(self.engine.astats()["documents"], before)

    def test_delete_missing_not_found(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.engine.delete_doc("doc-nope")
        self.assertEqual(str(ctx.exception), "document not found: doc-nope")


class TestDeleteConsistency(unittest.TestCase):
    """删除后的图谱一致性清理口径。"""

    def setUp(self) -> None:
        self.engine, _ = S.build_engine()

    def test_delete_doc_b_reports_summary(self) -> None:
        removed = self.engine.delete_doc("doc-b")
        self.assertEqual(removed, {"deleted_chunks": 1, "deleted_relations": 3, "deleted_entities": 3})

    def test_shared_entity_preserved_after_delete(self) -> None:
        self.engine.delete_doc("doc-b")
        self.assertIsNotNone(self.engine.graph.get_node("冷藏车厢"))

    def test_doc_b_only_entity_removed(self) -> None:
        self.engine.delete_doc("doc-b")
        self.assertIsNone(self.engine.graph.get_node("华南冷链专线"))
        self.assertIsNone(self.engine.graph.get_node("陈思远"))

    def test_counts_after_doc_b_delete(self) -> None:
        self.engine.delete_doc("doc-b")
        stats = self.engine.astats()
        self.assertEqual(stats["entities"], 10)
        self.assertEqual(stats["relations"], 8)
        self.assertEqual(stats["documents"], 3)

    def test_delete_all_returns_to_zero(self) -> None:
        for doc_id in ["doc-a", "doc-b", "doc-c", "doc-d"]:
            self.engine.delete_doc(doc_id)
        stats = self.engine.astats()
        self.assertEqual(stats["documents"], 0)
        self.assertEqual(stats["chunks"], 0)
        self.assertEqual(stats["entities"], 0)
        self.assertEqual(stats["relations"], 0)
        self.assertEqual(stats["entity_kv"], 0)
        self.assertEqual(stats["relation_kv"], 0)
        self.assertEqual(stats["vectors"], 0)
        self.assertEqual(stats["graph"], {"nodes": 0, "edges": 0, "described_nodes": 0})
        self.assertEqual(stats["docstatus"], {"failed": 0, "pending": 0, "processed": 0, "processing": 0})

    def test_delete_docstatus_record_gone(self) -> None:
        self.engine.delete_doc("doc-c")
        with self.assertRaises(NotFoundError):
            self.engine.docstatus.get_status("doc-c")

    def test_reinsert_after_delete(self) -> None:
        self.engine.delete_doc("doc-a")
        self.engine.llm._backends["extract"] = ScriptedLLM(
            {LLMRole.EXTRACT: [S.EXTRACT_BY_DOC["doc-a"]]}
        )
        self.engine.insert([{"doc_id": "doc-a", "text": S.CORPUS[0]["text"]}])
        stats = self.engine.astats()
        self.assertEqual(stats["documents"], 4)
        self.assertEqual(stats["entities"], 13)
        self.assertEqual(stats["relations"], 11)


class TestInsertShapes(unittest.TestCase):
    """文档输入形态与自动编号。"""

    def test_tuple_input_accepted(self) -> None:
        body = '{"entities": [{"name": "云岭生鲜", "type": "organization", "description": "客户"}], "relations": []}'
        engine = create_engine(
            config=Config(),
            llm=S.make_llm(extract=[body], keywords=[""], query=[""], vlm=[]),
        )
        stats = engine.insert([("doc-x", "云岭生鲜委托星舟物流配送生鲜")])
        self.assertEqual(stats.documents, 1)

    def test_blank_doc_id_auto_assigned(self) -> None:
        body = '{"entities": [{"name": "自动编号实体", "type": "concept", "description": "x"}], "relations": []}'
        engine = create_engine(
            config=Config(),
            llm=S.make_llm(extract=[body], keywords=[""], query=[""], vlm=[]),
        )
        engine.insert([{"doc_id": "", "text": "自动编号文本"}])
        self.assertEqual(engine.docstatus.list_by_status(DocStatus.PROCESSED), ["doc-1"])


class TestFailurePath(unittest.TestCase):
    """抽取失败路径：docstatus FAILED、异常上抛、errors 计数。"""

    def _bad_engine(self) -> object:
        llm = RoleLLM(
            extract=ScriptedLLM({LLMRole.EXTRACT: ["这不是合法 JSON"]}),
            keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
            query=ScriptedLLM({LLMRole.QUERY: [""]}),
            vlm=ScriptedLLM(),
        )
        return create_engine(config=Config(), llm=llm)

    def test_failure_raises(self) -> None:
        engine = self._bad_engine()
        with self.assertRaises(Exception):
            engine.insert([{"doc_id": "doc-x", "text": "含实体的抽取文本"}])

    def test_failure_marks_docstatus(self) -> None:
        engine = self._bad_engine()
        try:
            engine.insert([{"doc_id": "doc-x", "text": "含实体的抽取文本"}])
        except Exception:
            pass
        record = engine.docstatus.get_status("doc-x")
        self.assertEqual(record["status"], "failed")
        self.assertIn("invalid extraction json", record["error"])

    def test_failure_docstatus_recorded(self) -> None:
        engine = self._bad_engine()
        try:
            engine.insert([{"doc_id": "doc-x", "text": "含实体的抽取文本"}])
        except Exception:
            pass
        record = engine.docstatus.get_status("doc-x")
        self.assertEqual(record["status"], "failed")
        self.assertIsNotNone(record["error"])

    def test_failure_leaves_no_graph(self) -> None:
        engine = self._bad_engine()
        try:
            engine.insert([{"doc_id": "doc-x", "text": "含实体的抽取文本"}])
        except Exception:
            pass
        self.assertEqual(engine.astats()["entities"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
