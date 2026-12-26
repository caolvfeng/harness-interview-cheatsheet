# -*- coding: utf-8 -*-
"""wiki.py Wiki 生成/维护/回滚；datasource.py 连接器清单与增量同步。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import Chunk, MemoryStore, SyncEngine, WikiBuilder, WikiMaintainer  # noqa: E402
from mini_weknora import datasource  # noqa: E402
from mini_weknora.errors import NotFoundError  # noqa: E402


class WikiFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MemoryStore()
        self.tenant = self.store.create_tenant("t1")
        self.kb = self.store.create_kb(self.tenant.id, "kb-1", "document")
        self.store.add_chunk(Chunk(
            id="chk-0001", tenant_id=self.tenant.id, kb_id=self.kb.id, knowledge_id="doc-1",
            content="Alpha 和 Beta 共同发布了 Gamma 规范", heading_path=["产品"],
        ))


class TestWikiBuilder(WikiFixture):
    def test_build_returns_pages(self) -> None:
        result = WikiBuilder(self.store).build_wiki(self.tenant.id, self.kb.id)
        self.assertIn("产品", [p["title"] for p in result["pages"]])
        self.assertIn("Alpha", [p["title"] for p in result["pages"]])

    def test_toc_matches_pages(self) -> None:
        result = WikiBuilder(self.store).build_wiki(self.tenant.id, self.kb.id)
        self.assertEqual(len(result["toc"]), len(result["pages"]))
        self.assertEqual({t["id"] for t in result["toc"]}, {p["id"] for p in result["pages"]})

    def test_graph_nodes_and_edges(self) -> None:
        result = WikiBuilder(self.store).build_wiki(self.tenant.id, self.kb.id)
        self.assertTrue(result["graph"]["nodes"])
        self.assertTrue(result["graph"]["edges"])
        for edge in result["graph"]["edges"]:
            self.assertEqual(edge["relation"], "related_to")

    def test_page_dict_fields(self) -> None:
        result = WikiBuilder(self.store).build_wiki(self.tenant.id, self.kb.id)
        page = result["pages"][0]
        for field in ("id", "title", "markdown", "entities", "relations", "version"):
            self.assertIn(field, page)

    def test_empty_chunks_raise(self) -> None:
        empty = MemoryStore()
        et = empty.create_tenant("t")
        ek = empty.create_kb(et.id, "k", "document")
        with self.assertRaises(NotFoundError) as ctx:
            WikiBuilder(empty).build_wiki(et.id, ek.id)
        self.assertIn("no chunks in kb", str(ctx.exception))


class TestWikiMaintainer(WikiFixture):
    def setUp(self) -> None:
        super().setUp()
        self.builder = WikiBuilder(self.store)
        self.builder.build_wiki(self.tenant.id, self.kb.id)
        self.maintainer = WikiMaintainer(self.store)
        self.page_id = self.store.list_wiki_pages(self.tenant.id, self.kb.id)[0].id

    def test_update_increments_version(self) -> None:
        page = self.maintainer.update_from_sources(self.page_id, ["新事实一"], note="updated")
        self.assertEqual(page.version, 2)
        versions = self.store.list_wiki_versions(self.page_id)
        self.assertEqual(len(versions), 2)

    def test_detect_conflict(self) -> None:
        conflicts = self.maintainer.detect_conflicts("这里禁止吸烟", ["允许吸烟"])
        self.assertEqual(conflicts, ["允许吸烟"])

    def test_detect_no_conflict(self) -> None:
        self.assertEqual(self.maintainer.detect_conflicts("这里禁止吸烟", ["禁止吸烟"]), [])

    def test_rollback_restores_markdown(self) -> None:
        original = self.store.get_wiki_page(self.tenant.id, self.page_id).markdown
        self.maintainer.update_from_sources(self.page_id, ["改写内容"])
        page = self.maintainer.rollback(self.page_id, 1)
        self.assertEqual(page.markdown, original)
        self.assertEqual(page.version, 1)

    def test_rollback_missing_version(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.maintainer.rollback(self.page_id, 99)
        self.assertIn("version 99", str(ctx.exception))

    def test_rollback_missing_page(self) -> None:
        with self.assertRaises(NotFoundError):
            self.maintainer.rollback("wiki-99", 1)

    def test_wiki_graph(self) -> None:
        graph = self.maintainer.wiki_graph(self.tenant.id, self.kb.id)
        self.assertTrue(graph["nodes"])
        self.assertTrue(graph["edges"])


class TestConnectorList(unittest.TestCase):
    def test_connectors_exact_eleven(self) -> None:
        self.assertEqual(len(datasource.CONNECTORS), 11)
        self.assertEqual(
            set(datasource.CONNECTORS),
            {"confluence", "dingtalk", "feishu", "gitlab", "ima", "nextcloud",
             "notion", "rss", "seafile", "wecomdrive", "yuque"},
        )

    def test_connector_config_defaults(self) -> None:
        cfg = datasource.ConnectorConfig(kind="feishu", name="n")
        self.assertEqual(cfg.options, {})
        self.assertEqual(cfg.cursor, "")

    def test_sync_result_defaults(self) -> None:
        res = datasource.SyncResult()
        self.assertEqual((res.added, res.updated, res.skipped, res.deleted), (0, 0, 0, 0))
        self.assertEqual(res.new_cursor, "")


class TestFakeConnector(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = datasource.ConnectorConfig(kind="feishu", name="文档", options={"total": 3})
        self.conn = datasource.FakeConnector(self.cfg)

    def test_list_all(self) -> None:
        self.assertEqual(len(self.conn.list_all()), 3)

    def test_since_empty_returns_all(self) -> None:
        self.assertEqual(len(self.conn.since("")), 3)

    def test_since_cursor_tail(self) -> None:
        self.assertEqual([e["id"] for e in self.conn.since("2")], ["feishu-3"])

    def test_last_entry_deleted(self) -> None:
        self.assertTrue(self.conn.list_all()[-1]["deleted"])
        self.assertFalse(self.conn.list_all()[0]["deleted"])


class TestSyncEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MemoryStore()
        self.tenant = self.store.create_tenant("t1")
        self.kb = self.store.create_kb(self.tenant.id, "kb-1", "document")
        self.engine = SyncEngine(self.store)
        self.cfg = datasource.ConnectorConfig(kind="feishu", name="文档", options={"total": 3})

    def test_first_sync(self) -> None:
        result = self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.assertEqual(result.added, 2)
        self.assertEqual(result.deleted, 0)
        self.assertEqual(result.new_cursor, "3")

    def test_second_sync_incremental(self) -> None:
        first = self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.cfg.cursor = first.new_cursor
        second = self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.assertEqual(second.added, 0)
        self.assertEqual(second.updated, 0)
        self.assertEqual(second.skipped, 0)

    def test_signature_change_counts_updated(self) -> None:
        self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.engine._signatures["feishu-1"] = "stale"
        result = self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.assertEqual(result.updated, 1)

    def test_deleted_entry_propagates(self) -> None:
        knowledge = self.store.create_knowledge(
            self.tenant.id, self.kb.id, "old", source_type="feishu", source_ref="feishu-3",
        )
        result = self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.assertEqual(result.deleted, 1)
        self.assertTrue(self.store.get_knowledge(self.tenant.id, knowledge.id).deleted)

    def test_cursor_advances(self) -> None:
        result = self.engine.sync_once(self.tenant.id, self.kb.id, self.cfg)
        self.assertTrue(result.new_cursor.isdigit())


if __name__ == "__main__":
    unittest.main()
