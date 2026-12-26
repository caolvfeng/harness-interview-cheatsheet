# -*- coding: utf-8 -*-
"""dialog.py RagService 会话、多轮追问改写、检索回答编排。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import (  # noqa: E402
    HashEmbedding, HybridIndex, IndexRecord, MemoryStore, RagService,
    RetrievalConfig, ScriptedChatModel,
)
from mini_weknora.errors import NotFoundError  # noqa: E402


class DialogFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MemoryStore()
        self.tenant = self.store.create_tenant("t1")
        self.user = self.store.create_user("u1")
        self.kb = self.store.create_kb(self.tenant.id, "kb-1", "document", creator_id=self.user.id)
        self.index = HybridIndex()
        self.emb = HashEmbedding()
        self.model = ScriptedChatModel()
        self.cfg = RetrievalConfig(top_k=3)
        self.service = RagService(self.store, self.index, self.emb, self.cfg, self.model)
        self.index.add([IndexRecord(
            id="chk-0001", kb_id=self.kb.id, tenant_id=self.tenant.id,
            vector=self.emb.embed("比亚迪海豹价格"), text="海豹售价约 20 万元",
            metadata={"knowledge_id": "doc-1"},
        )])


class TestSession(DialogFixture):
    def test_create_session(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [self.kb.id])
        self.assertTrue(sess.id)
        self.assertEqual(sess.session.tenant_id, self.tenant.id)
        self.assertEqual(sess.messages, [])

    def test_add_message(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [])
        msg = self.service.add_message(sess.session, "user", "你好")
        self.assertEqual(msg.role, "user")
        self.assertEqual(len(self.store.list_messages(self.tenant.id, sess.id)), 1)


class TestAsk(DialogFixture):
    def test_ask_returns_contract_fields(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [self.kb.id])
        result = self.service.ask(self.tenant.id, sess.id, "海豹多少钱")
        self.assertIn("answer", result)
        self.assertIn("citations", result)
        self.assertIn("used_chunks", result)
        self.assertIn("refused", result)
        self.assertIn("query_plan", result)

    def test_ask_with_evidence(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [self.kb.id])
        result = self.service.ask(self.tenant.id, sess.id, "海豹多少钱")
        self.assertFalse(result["refused"])
        self.assertEqual(result["used_chunks"], 1)
        self.assertEqual(len(result["citations"]), 1)

    def test_ask_refused_with_empty_index(self) -> None:
        empty = RagService(self.store, HybridIndex(), self.emb, self.cfg, self.model)
        sess = empty.create_session(self.tenant.id, self.user.id, [])
        result = empty.ask(self.tenant.id, sess.id, "随便问")
        self.assertTrue(result["refused"])
        self.assertEqual(result["used_chunks"], 0)

    def test_messages_persisted_after_ask(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [self.kb.id])
        self.service.ask(self.tenant.id, sess.id, "海豹多少钱")
        msgs = self.store.list_messages(self.tenant.id, sess.id)
        self.assertEqual([m.role for m in msgs], ["user", "assistant"])

    def test_second_turn_pronoun_rewrite(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [self.kb.id])
        self.service.ask(self.tenant.id, sess.id, "海豹价格")
        result = self.service.ask(self.tenant.id, sess.id, "它续航呢")
        self.assertIn("海豹价格", result["query_plan"]["rewritten"])


class TestErrorPaths(DialogFixture):
    def test_missing_session(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.service.ask(self.tenant.id, "sess-99", "x")
        self.assertIn("session sess-99 not found", str(ctx.exception))

    def test_cross_tenant_session(self) -> None:
        sess = self.service.create_session(self.tenant.id, self.user.id, [])
        with self.assertRaises(NotFoundError):
            self.service.ask("tenant-99", sess.id, "x")

    def test_rewrite_followup(self) -> None:
        history = [{"role": "user", "content": "海豹价格"}]
        rewritten = self.service.rewrite_followup("它怎么样", history)
        self.assertIn("海豹价格", rewritten)

    def test_rewrite_followup_no_history(self) -> None:
        self.assertEqual(self.service.rewrite_followup("价格", []), "价格")


if __name__ == "__main__":
    unittest.main()
