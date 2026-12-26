# -*- coding: utf-8 -*-
"""repo.py MemoryDB：租户 / 知识库 / 文档 / 任务 / 分块 / 会话 / 模型注册与隔离语义。"""
import unittest

from mini_ragflow.entities import Chunk, Message
from mini_ragflow.errors import NotFoundError, PermissionDeniedError, ValidationError
from mini_ragflow.repo import MemoryDB


def _make_db():
    db = MemoryDB()
    t1 = db.create_tenant("租户甲")
    t2 = db.create_tenant("租户乙")
    return db, t1, t2


def _make_chunk(db, kb, doc, cid, tokens=10):
    return Chunk(
        id=cid, doc_id=doc.id, kb_id=kb.id, content=f"正文{cid}", tokens=tokens,
        doc_name=doc.name,
    )


class TestTenant(unittest.TestCase):
    def test_create_tenant(self):
        db, t1, _ = _make_db()
        self.assertTrue(t1.id.startswith("tenant-"))
        self.assertEqual(t1.name, "租户甲")
        self.assertTrue(t1.api_key)
        self.assertEqual(db.stats()["tenants"], 2)

    def test_unknown_tenant_rejected_for_kb(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError) as ctx:
            db.create_knowledgebase("tenant-9999", "幽灵库")
        self.assertIn("tenant not found", str(ctx.exception))


class TestKnowledgebase(unittest.TestCase):
    def test_create_kb_defaults(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        self.assertTrue(kb.id.startswith("kb-"))
        self.assertEqual(kb.tenant_id, t1.id)
        self.assertEqual(kb.description, "")
        self.assertEqual(kb.chunk_method, "naive")
        self.assertEqual(kb.parser_config, {})
        self.assertEqual(kb.embedding_model, "bge-m3@local")

    def test_get_kb_round_trip(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        got = db.get_knowledgebase(kb.id, t1.id)
        self.assertEqual(got.id, kb.id)

    def test_list_kb_is_tenant_isolated(self):
        db, t1, t2 = _make_db()
        db.create_knowledgebase(t1.id, "甲库")
        db.create_knowledgebase(t2.id, "乙库")
        self.assertEqual([k.name for k in db.list_knowledgebases(t1.id)], ["甲库"])
        self.assertEqual([k.name for k in db.list_knowledgebases(t2.id)], ["乙库"])

    def test_get_kb_not_found(self):
        db, t1, _ = _make_db()
        with self.assertRaises(NotFoundError) as ctx:
            db.get_knowledgebase("kb-9999", t1.id)
        self.assertIn("knowledgebase not found", str(ctx.exception))

    def test_get_kb_permission_denied(self):
        db, t1, t2 = _make_db()
        kb = db.create_knowledgebase(t1.id, "甲库")
        with self.assertRaises(PermissionDeniedError) as ctx:
            db.get_knowledgebase(kb.id, t2.id)
        self.assertIn("belongs to another tenant", str(ctx.exception))


class TestDocument(unittest.TestCase):
    def test_add_document_size_and_defaults(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        content = "线束与铜价成本测算"
        doc = db.add_document(kb.id, t1.id, "报价.txt", content)
        self.assertTrue(doc.id.startswith("doc-"))
        self.assertEqual(doc.size, len(content))
        self.assertEqual(doc.parser_id, "naive")
        self.assertEqual(db.document_content(doc.id), content)

    def test_add_document_explicit_parser(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "qa.txt", "问答", parser_id="qa")
        self.assertEqual(doc.parser_id, "qa")

    def test_add_document_unknown_parser_raises(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        with self.assertRaises(ValidationError):
            db.add_document(kb.id, t1.id, "x.txt", "x", parser_id="nope")

    def test_get_document_round_trip(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        got = db.get_document(doc.id, t1.id)
        self.assertEqual(got.id, doc.id)

    def test_get_document_not_found(self):
        db, t1, _ = _make_db()
        with self.assertRaises(NotFoundError) as ctx:
            db.get_document("doc-9999", t1.id)
        self.assertIn("document not found", str(ctx.exception))

    def test_get_document_permission_denied(self):
        db, t1, t2 = _make_db()
        kb = db.create_knowledgebase(t1.id, "甲库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        with self.assertRaises(PermissionDeniedError) as ctx:
            db.get_document(doc.id, t2.id)
        self.assertIn("belongs to another tenant", str(ctx.exception))

    def test_get_document_without_tenant_checks_nothing(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        self.assertEqual(db.get_document(doc.id).id, doc.id)

    def test_list_documents_by_kb_and_tenant(self):
        db, t1, t2 = _make_db()
        kb1 = db.create_knowledgebase(t1.id, "甲库")
        kb2 = db.create_knowledgebase(t2.id, "乙库")
        db.add_document(kb1.id, t1.id, "a.pdf", "1")
        db.add_document(kb1.id, t1.id, "b.pdf", "2")
        db.add_document(kb2.id, t2.id, "c.pdf", "3")
        self.assertEqual(len(db.list_documents(kb1.id, t1.id)), 2)
        self.assertEqual(len(db.list_documents(kb2.id, t2.id)), 1)

    def test_document_content_not_found(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError):
            db.document_content("doc-9999")

    def test_add_document_cross_tenant_denied(self):
        db, t1, t2 = _make_db()
        kb = db.create_knowledgebase(t1.id, "甲库")
        with self.assertRaises(PermissionDeniedError):
            db.add_document(kb.id, t2.id, "x.pdf", "内容")


class TestTask(unittest.TestCase):
    def test_create_task_defaults(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        task = db.create_task(doc.id)
        self.assertTrue(task.id.startswith("task-"))
        self.assertEqual(task.doc_id, doc.id)
        self.assertEqual(task.from_page, 0)
        self.assertEqual(task.to_page, 100000000)
        self.assertEqual(task.task_type, "")

    def test_get_task_round_trip_and_not_found(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        task = db.create_task(doc.id)
        self.assertEqual(db.get_task(task.id).id, task.id)
        with self.assertRaises(NotFoundError) as ctx:
            db.get_task("task-9999")
        self.assertIn("task not found", str(ctx.exception))

    def test_list_tasks_by_doc(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        db.create_task(doc.id)
        db.create_task(doc.id)
        self.assertEqual(len(db.list_tasks(doc.id)), 2)

    def test_create_task_unknown_doc(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError) as ctx:
            db.create_task("doc-9999")
        self.assertIn("document not found", str(ctx.exception))


class TestChunks(unittest.TestCase):
    def _doc(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        return db, kb, doc

    def test_add_chunks_syncs_doc_and_kb(self):
        db, kb, doc = self._doc()
        chunks = [
            _make_chunk(db, kb, doc, "chunk-0001", tokens=10),
            _make_chunk(db, kb, doc, "chunk-0002", tokens=15),
        ]
        db.add_chunks(kb.id, doc.id, chunks)
        self.assertEqual(doc.chunk_count, 2)
        self.assertEqual(doc.token_count, 25)
        self.assertEqual(kb.chunk_num, 2)
        self.assertEqual(kb.token_num, 25)

    def test_list_chunks_filters(self):
        db, kb, doc = self._doc()
        c1 = _make_chunk(db, kb, doc, "chunk-0001")
        c2 = _make_chunk(db, kb, doc, "chunk-0002")
        db.add_chunks(kb.id, doc.id, [c1, c2])
        self.assertEqual(len(db.list_chunks(kb_id=kb.id)), 2)
        self.assertEqual(len(db.list_chunks(doc_id=doc.id)), 2)
        self.assertEqual(len(db.list_chunks(kb_id="kb-9999")), 0)

    def test_list_chunks_tenant_isolation(self):
        db, kb, doc = self._doc()
        db.add_chunks(kb.id, doc.id, [_make_chunk(db, kb, doc, "chunk-0001")])
        self.assertEqual(len(db.list_chunks(tenant_id="tenant-0001")), 1)
        self.assertEqual(len(db.list_chunks(tenant_id="tenant-0002")), 0)

    def test_delete_chunks_resets_counts(self):
        db, kb, doc = self._doc()
        db.add_chunks(kb.id, doc.id, [_make_chunk(db, kb, doc, "chunk-0001", tokens=12)])
        db.delete_chunks(doc.id)
        self.assertEqual(db.list_chunks(doc_id=doc.id), [])
        self.assertEqual(doc.chunk_count, 0)
        self.assertEqual(doc.token_count, 0)
        self.assertEqual(kb.chunk_num, 0)
        self.assertEqual(kb.token_num, 0)


class TestConversation(unittest.TestCase):
    def test_create_and_get_conversation(self):
        db, t1, _ = _make_db()
        conv = db.create_conversation(t1.id, ["kb-0001"])
        self.assertTrue(conv.id.startswith("conv-"))
        self.assertEqual(conv.dialog_id, "default")
        self.assertEqual(conv.kb_ids, ["kb-0001"])
        self.assertEqual(db.get_conversation(conv_id=conv.id).id, conv.id)

    def test_get_conversation_not_found(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError) as ctx:
            db.get_conversation("conv-9999")
        self.assertIn("conversation not found", str(ctx.exception))

    def test_append_message(self):
        db, t1, _ = _make_db()
        conv = db.create_conversation(t1.id, [])
        db.append_message(conv.id, Message(role="user", content="你好"))
        self.assertEqual(len(conv.messages), 1)
        self.assertEqual(conv.messages[0].content, "你好")

    def test_create_conversation_unknown_tenant(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError):
            db.create_conversation("tenant-9999", [])


class TestModel(unittest.TestCase):
    def test_register_model_defaults(self):
        db, t1, _ = _make_db()
        cfg = db.register_model(t1.id, "local", "bge-m3", kind="embedding")
        self.assertTrue(cfg.model_id.startswith("model-"))
        self.assertEqual(cfg.kind, "embedding")
        self.assertEqual(cfg.version, "v1")
        self.assertTrue(cfg.enabled)

    def test_list_models_tenant_isolation(self):
        db, t1, t2 = _make_db()
        db.register_model(t1.id, "local", "m1")
        db.register_model(t2.id, "local", "m2")
        self.assertEqual([m.model_name for m in db.list_models(t1.id)], ["m1"])
        self.assertEqual([m.model_name for m in db.list_models(t2.id)], ["m2"])

    def test_get_model_not_found(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError) as ctx:
            db.get_model("model-9999")
        self.assertIn("model not found", str(ctx.exception))

    def test_register_model_unknown_tenant(self):
        db, _, _ = _make_db()
        with self.assertRaises(NotFoundError):
            db.register_model("tenant-9999", "local", "m")


class TestStats(unittest.TestCase):
    def test_stats_keys_and_values(self):
        db, t1, _ = _make_db()
        kb = db.create_knowledgebase(t1.id, "成本库")
        doc = db.add_document(kb.id, t1.id, "a.pdf", "内容")
        db.create_task(doc.id)
        db.add_chunks(kb.id, doc.id, [_make_chunk(db, kb, doc, "chunk-0001")])
        db.create_conversation(t1.id, [kb.id])
        db.register_model(t1.id, "local", "bge-m3")
        stats = db.stats()
        self.assertEqual(
            set(stats.keys()),
            {"tenants", "kbs", "docs", "tasks", "chunks", "conversations", "models"},
        )
        self.assertEqual(stats["tenants"], 2)
        self.assertEqual(stats["kbs"], 1)
        self.assertEqual(stats["docs"], 1)
        self.assertEqual(stats["tasks"], 1)
        self.assertEqual(stats["chunks"], 1)
        self.assertEqual(stats["conversations"], 1)
        self.assertEqual(stats["models"], 1)


if __name__ == "__main__":
    unittest.main()
