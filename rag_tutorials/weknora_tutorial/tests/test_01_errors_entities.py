# -*- coding: utf-8 -*-
"""errors.py 异常族与 entities.py 枚举、领域对象默认值。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import entities, errors  # noqa: E402


class TestErrorCodeTable(unittest.TestCase):
    def test_six_entries_and_tuples(self) -> None:
        self.assertEqual(len(errors.ERROR_CODES), 6)
        expected = {
            "WeKnoraError": (1000, "internal_error"),
            "NotFoundError": (1001, "not_found"),
            "PermissionDeniedError": (1002, "permission_denied"),
            "ValidationError": (1003, "validation_error"),
            "ConflictError": (1004, "conflict"),
            "QuotaError": (1005, "quota_exceeded"),
        }
        self.assertEqual(errors.ERROR_CODES, expected)


class TestErrorHierarchy(unittest.TestCase):
    SUBCLASSES = (
        errors.NotFoundError, errors.PermissionDeniedError, errors.ValidationError,
        errors.ConflictError, errors.QuotaError,
    )

    def test_root_and_inheritance(self) -> None:
        self.assertTrue(issubclass(errors.WeKnoraError, Exception))
        for cls in self.SUBCLASSES:
            self.assertTrue(issubclass(cls, errors.WeKnoraError), cls.__name__)
            self.assertIsNot(cls, errors.WeKnoraError)

    def test_subclass_attributes(self) -> None:
        self.assertEqual((errors.NotFoundError.code, errors.NotFoundError.status, errors.NotFoundError.numeric),
                         ("not_found", 404, 1001))
        self.assertEqual((errors.PermissionDeniedError.code, errors.PermissionDeniedError.status,
                          errors.PermissionDeniedError.numeric), ("permission_denied", 403, 1002))
        self.assertEqual((errors.ValidationError.code, errors.ValidationError.status, errors.ValidationError.numeric),
                         ("validation_error", 400, 1003))
        self.assertEqual((errors.ConflictError.code, errors.ConflictError.status, errors.ConflictError.numeric),
                         ("conflict", 409, 1004))
        self.assertEqual((errors.QuotaError.code, errors.QuotaError.status, errors.QuotaError.numeric),
                         ("quota_exceeded", 429, 1005))

    def test_message_and_str(self) -> None:
        exc = errors.ValidationError("bad input")
        self.assertEqual(exc.message, "bad input")
        self.assertEqual(str(exc), "bad input")

    def test_details_default_and_copy(self) -> None:
        exc = errors.WeKnoraError("x", details={"k": 1})
        self.assertEqual(exc.details, {"k": 1})
        payload = {"k": 1}
        errors.WeKnoraError("x", details=payload)
        payload["k"] = 99
        self.assertEqual(exc.details, {"k": 1})

    def test_code_tuple_and_root_default(self) -> None:
        self.assertEqual(errors.PermissionDeniedError("d").code_tuple, (1002, "permission_denied"))
        root = errors.WeKnoraError("boom")
        self.assertEqual((root.code, root.status, root.numeric), ("internal_error", 500, 1000))

    def test_role_denied_message(self) -> None:
        self.assertEqual(
            errors.role_denied("viewer", "contributor"),
            "permission denied: role viewer < required contributor",
        )


class TestEnums(unittest.TestCase):
    def test_tenant_and_org_roles(self) -> None:
        self.assertEqual([r.value for r in entities.TenantRole],
                         ["owner", "admin", "contributor", "viewer"])
        self.assertEqual([r.value for r in entities.OrgRole], ["admin", "editor", "viewer"])

    def test_kb_and_chunk_type(self) -> None:
        self.assertEqual([r.value for r in entities.KBType], ["document", "faq", "wiki"])
        self.assertEqual(
            [r.value for r in entities.ChunkType],
            ["text", "parent_text", "image_ocr", "image_caption", "summary",
             "entity", "relationship", "faq", "web_search", "table_summary", "wiki_page"],
        )

    def test_task_status_stage_kind(self) -> None:
        self.assertEqual(
            [r.value for r in entities.TaskStatus],
            ["pending", "processing", "retrying", "completed", "failed", "dead"])
        self.assertEqual([r.value for r in entities.TaskStage],
                         ["parse", "chunk", "embed", "index", "publish"])
        self.assertEqual([r.value for r in entities.ParsedKind],
                         ["markdown", "text", "html", "csv", "unknown"])

    def test_enum_value_matches_raw(self) -> None:
        self.assertIs(entities.TenantRole("owner"), entities.TenantRole.OWNER)
        self.assertEqual(entities.TaskStage.PUBLISH.value, "publish")


class TestDataclassDefaults(unittest.TestCase):
    def test_party_objects(self) -> None:
        t = entities.Tenant(id="tenant-1", name="Acme")
        self.assertEqual((t.description, t.created_seq), ("", 0))
        u = entities.User(id="user-1", name="Alice")
        self.assertEqual((u.email, u.org_role), ("", entities.OrgRole.VIEWER.value))
        m = entities.TenantMember(user_id="u", tenant_id="t")
        self.assertEqual(m.role, entities.TenantRole.VIEWER.value)

    def test_knowledge_objects(self) -> None:
        kb = entities.KnowledgeBase(id="kb-1", tenant_id="t", name="库")
        self.assertEqual((kb.type, kb.description, kb.creator_id, kb.embedding_model_id),
                         (entities.KBType.DOCUMENT.value, "", "", ""))
        self.assertEqual((kb.shared_with, kb.created_seq), ([], 0))
        k = entities.Knowledge(id="doc-1", tenant_id="t", kb_id="kb-1", name="文档")
        self.assertEqual((k.source_type, k.source_ref, k.deleted), ("upload", "", False))
        c = entities.Chunk(id="chk-1", tenant_id="t", kb_id="kb-1", knowledge_id="d", content="x")
        self.assertEqual((c.parent_id, c.heading_path, c.kind, c.metadata, c.tokens, c.index_text),
                         ("", [], entities.ChunkType.TEXT.value, {}, 0, ""))

    def test_session_message_citation(self) -> None:
        s = entities.Session(id="sess-1", tenant_id="t", user_id="u")
        self.assertEqual((s.kb_ids, s.title, s.created_seq), ([], "", 0))
        m = entities.Message(id="msg-1", session_id="s", role="user", content="x")
        self.assertEqual((m.citations, m.is_fallback), ([], False))
        self.assertIsNone(m.query_plan)
        c = entities.Citation(index=1, kb_id="k", knowledge_id="d", chunk_id="c")
        self.assertEqual(c.score, 0.0)

    def test_model_agent_config(self) -> None:
        s = entities.ModelSpec(kind="chat", name="m")
        self.assertEqual((s.provider, s.model_id), ("", ""))
        a = entities.AgentConfig(name="agent")
        self.assertEqual((a.model_id, a.tools, a.max_steps), ("", [], 8))
        self.assertTrue(a.stop_on_no_new_evidence)

    def test_wiki_objects(self) -> None:
        p = entities.WikiPage(id="wiki-1", tenant_id="t", kb_id="k", title="T", markdown="M")
        self.assertEqual((p.entities, p.relations, p.version), ([], [], 1))
        v = entities.WikiVersion(page_id="wiki-1", version=1, markdown="M")
        self.assertEqual(v.note, "")

    def test_governance_memory_task(self) -> None:
        r = entities.AuditRecord(id="audit-1", tenant_id="t", actor="u", action="a", resource="r")
        self.assertEqual((r.detail, r.result), ({}, "success"))
        d = entities.DataSourceConfig(id="ds-1", tenant_id="t", kind="feishu", name="n")
        self.assertEqual((d.options, d.cursor), ({}, ""))
        mem = entities.MemoryItem(id="mem-1", tenant_id="t", subject="s", content="c")
        self.assertEqual(mem.status, "pending")
        t = entities.TaskRecord(id="task-1", tenant_id="t", type="ingest")
        self.assertEqual((t.status, t.retry, t.max_retry),
                         (entities.TaskStatus.PENDING.value, 0, 3))
        self.assertEqual((t.stage, t.leased_by, t.lease_expires_seq, t.error), ("", "", 0, ""))


if __name__ == "__main__":
    unittest.main()
