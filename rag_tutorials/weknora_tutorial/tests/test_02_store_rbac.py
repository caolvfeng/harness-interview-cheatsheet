# -*- coding: utf-8 -*-
"""store.py 多租户仓储 CRUD / 隔离，rbac.py 角色等级与知识库访问判定。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import Chunk, MemoryStore, rbac  # noqa: E402
from mini_weknora import Message, TenantMember, User, KnowledgeBase  # noqa: E402
from mini_weknora.errors import ConflictError, NotFoundError, PermissionDeniedError  # noqa: E402


class StoreFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MemoryStore()
        self.tenant = self.store.create_tenant("Acme")
        self.other = self.store.create_tenant("Other")
        self.alice = self.store.create_user("Alice", org_role="editor")
        self.bob = self.store.create_user("Bob", org_role="viewer")
        self.store.add_member(self.tenant.id, self.alice.id, "contributor")
        self.store.add_member(self.tenant.id, self.bob.id, "viewer")
        self.kb = self.store.create_kb(self.tenant.id, "制度库", "document", creator_id=self.alice.id)


class TestTenantUserMember(StoreFixture):
    def test_tenant_roundtrip_missing_list(self) -> None:
        self.assertEqual(self.store.get_tenant(self.tenant.id).name, "Acme")
        with self.assertRaises(NotFoundError) as ctx:
            self.store.get_tenant("tenant-99")
        self.assertIn("tenant tenant-99 not found", str(ctx.exception))
        self.assertEqual([t.id for t in self.store.list_tenants()], [self.tenant.id, self.other.id])

    def test_user_roundtrip_and_missing(self) -> None:
        self.assertEqual(self.store.get_user(self.alice.id).name, "Alice")
        with self.assertRaises(NotFoundError) as ctx:
            self.store.get_user("user-99")
        self.assertIn("user user-99 not found", str(ctx.exception))

    def test_member_roundtrip_missing(self) -> None:
        self.assertEqual(self.store.get_member(self.tenant.id, self.alice.id).role, "contributor")
        with self.assertRaises(NotFoundError) as exc:
            self.store.get_member(self.tenant.id, "user-99")
        self.assertIn("member of user user-99", str(exc.exception))
        with self.assertRaises(NotFoundError):
            self.store.add_member("tenant-99", self.alice.id, "viewer")


class TestKnowledgeBase(StoreFixture):
    def test_kb_roundtrip_cross_tenant_isolation(self) -> None:
        self.assertEqual(self.store.get_kb(self.tenant.id, self.kb.id).name, "制度库")
        with self.assertRaises(NotFoundError) as ctx:
            self.store.get_kb(self.other.id, self.kb.id)
        self.assertIn("kb kb-1 not found", str(ctx.exception))
        self.assertEqual([k.id for k in self.store.list_kbs(self.tenant.id)], [self.kb.id])
        self.assertEqual(self.store.list_kbs(self.other.id), [])
        with self.assertRaises(NotFoundError):
            self.store.list_kbs("tenant-99")

    def test_share_kb_once_and_isolation(self) -> None:
        self.store.share_kb(self.tenant.id, self.kb.id, self.bob.id)
        self.store.share_kb(self.tenant.id, self.kb.id, self.bob.id)
        self.assertEqual(self.kb.shared_with, [self.bob.id])
        with self.assertRaises(NotFoundError):
            self.store.share_kb(self.other.id, self.kb.id, self.bob.id)


class TestKnowledgeChunk(StoreFixture):
    def setUp(self) -> None:
        super().setUp()
        self.doc = self.store.create_knowledge(self.tenant.id, self.kb.id, "onboarding.md")

    def test_knowledge_roundtrip_isolation_filter(self) -> None:
        self.assertEqual(self.store.get_knowledge(self.tenant.id, self.doc.id).name, "onboarding.md")
        with self.assertRaises(NotFoundError):
            self.store.get_knowledge(self.other.id, self.doc.id)
        other_kb = self.store.create_kb(self.tenant.id, "另一个库", "document")
        self.store.create_knowledge(self.tenant.id, other_kb.id, "x.md")
        self.assertEqual(len(self.store.list_knowledge(self.tenant.id, self.kb.id)), 1)
        self.assertEqual(len(self.store.list_knowledge(self.tenant.id)), 2)

    def test_mark_deleted(self) -> None:
        self.store.mark_knowledge_deleted(self.tenant.id, self.doc.id)
        self.assertTrue(self.store.get_knowledge(self.tenant.id, self.doc.id).deleted)

    def test_chunk_add_dup_isolation(self) -> None:
        def make(cid: str) -> Chunk:
            return Chunk(id=cid, tenant_id=self.tenant.id, kb_id=self.kb.id,
                         knowledge_id=self.doc.id, content="正文")
        self.store.add_chunk(make("chk-0001"))
        self.assertEqual(self.store.get_chunk(self.tenant.id, "chk-0001").content, "正文")
        with self.assertRaises(ConflictError) as ctx:
            self.store.add_chunk(make("chk-0001"))
        self.assertIn("already exists", str(ctx.exception))
        with self.assertRaises(NotFoundError):
            self.store.get_chunk(self.other.id, "chk-0001")
        self.assertEqual(len(self.store.list_chunks(self.tenant.id, self.kb.id)), 1)
        self.assertEqual(self.store.list_chunks(self.other.id), [])


class TestSessionMessage(StoreFixture):
    def test_session_roundtrip_cross_tenant(self) -> None:
        sess = self.store.create_session(self.tenant.id, self.alice.id, [self.kb.id])
        self.assertEqual(self.store.get_session(self.tenant.id, sess.id).user_id, self.alice.id)
        with self.assertRaises(NotFoundError):
            self.store.get_session(self.other.id, sess.id)

    def test_message_missing_session_and_list(self) -> None:
        msg = Message(id="msg-1", session_id="sess-99", role="user", content="x")
        with self.assertRaises(NotFoundError) as ctx:
            self.store.add_message(msg)
        self.assertIn("session sess-99 not found", str(ctx.exception))
        sess = self.store.create_session(self.tenant.id, self.alice.id, [])
        self.store.add_message(Message(id="msg-1", session_id=sess.id, role="user", content="q"))
        self.assertEqual(len(self.store.list_messages(self.tenant.id, sess.id)), 1)


class TestWikiDatasourceMemory(StoreFixture):
    def test_wiki_conflict_version(self) -> None:
        from mini_weknora import WikiPage
        p = WikiPage(id="wiki-1", tenant_id=self.tenant.id, kb_id=self.kb.id, title="T", markdown="v1")
        self.store.add_wiki_page(p)
        with self.assertRaises(ConflictError):
            self.store.add_wiki_page(p)
        v1 = self.store.save_wiki_version("wiki-1", "v1", note="initial")
        v2 = self.store.save_wiki_version("wiki-1", "v2")
        self.assertEqual((v1.version, v2.version, len(self.store.list_wiki_versions("wiki-1"))), (1, 2, 2))
        with self.assertRaises(NotFoundError):
            self.store.save_wiki_version("wiki-99", "x")

    def test_datasource_isolation(self) -> None:
        from mini_weknora import DataSourceConfig
        ds = DataSourceConfig(id="ds-1", tenant_id=self.tenant.id, kind="feishu", name="n")
        self.store.save_datasource(ds)
        self.assertEqual(self.store.get_datasource(self.tenant.id, "ds-1").kind, "feishu")
        with self.assertRaises(NotFoundError):
            self.store.get_datasource(self.other.id, "ds-1")
        self.assertEqual(len(self.store.list_datasources(self.tenant.id)), 1)

    def test_memory_isolation_and_filter(self) -> None:
        from mini_weknora import MemoryItem
        self.store.add_memory(MemoryItem(id="mem-1", tenant_id=self.tenant.id, subject="s", content="c"))
        self.assertEqual(self.store.get_memory(self.tenant.id, "mem-1").subject, "s")
        with self.assertRaises(NotFoundError):
            self.store.get_memory(self.other.id, "mem-1")
        self.assertEqual(len(self.store.list_memory(self.tenant.id, "pending")), 1)
        self.assertEqual(self.store.list_memory(self.tenant.id, "approved"), [])


class TestRoleLevelTables(unittest.TestCase):
    def test_exact_dicts(self) -> None:
        self.assertEqual(rbac.TENANT_ROLE_LEVEL, {"owner": 40, "admin": 30, "contributor": 20, "viewer": 10})
        self.assertEqual(rbac.ORG_ROLE_LEVEL, {"admin": 3, "editor": 2, "viewer": 1})

    def test_tenant_matrix_16(self) -> None:
        for actual, a in rbac.TENANT_ROLE_LEVEL.items():
            for required, r in rbac.TENANT_ROLE_LEVEL.items():
                self.assertEqual(rbac.has_tenant_permission(actual, required), a >= r)

    def test_org_matrix_and_unknown(self) -> None:
        for actual, a in rbac.ORG_ROLE_LEVEL.items():
            for required, r in rbac.ORG_ROLE_LEVEL.items():
                self.assertEqual(rbac.has_org_permission(actual, required), a >= r)
        self.assertFalse(rbac.has_tenant_permission("nobody", "viewer"))
        self.assertFalse(rbac.has_org_permission("nobody", "viewer"))


class TestAccessContext(unittest.TestCase):
    def test_defaults_and_from_member(self) -> None:
        ctx = rbac.AccessContext(user_id="u", tenant_id="t")
        self.assertEqual((ctx.tenant_role, ctx.org_role), ("viewer", "viewer"))
        user = User(id="u1", name="A", org_role="editor")
        member = TenantMember(user_id="u1", tenant_id="t1", role="admin")
        ctx2 = rbac.AccessContext.from_member(user, member)
        self.assertEqual((ctx2.user_id, ctx2.tenant_id, ctx2.tenant_role, ctx2.org_role),
                         ("u1", "t1", "admin", "editor"))


class TestRequireTenantRole(unittest.TestCase):
    def test_pass_and_deny(self) -> None:
        ctx = rbac.AccessContext(user_id="u", tenant_id="t", tenant_role="viewer")
        rbac.require_tenant_role(ctx, "viewer")
        with self.assertRaises(PermissionDeniedError) as exc:
            rbac.require_tenant_role(ctx, "contributor")
        self.assertEqual(str(exc.exception), "permission denied: role viewer < required contributor")
        admin = rbac.AccessContext(user_id="u", tenant_id="t", tenant_role="admin")
        rbac.require_tenant_role(admin, "contributor")
        with self.assertRaises(PermissionDeniedError):
            rbac.require_tenant_role(admin, "owner")


class TestCanAccessKb(unittest.TestCase):
    def _kb(self, creator: str = "", shared=None) -> KnowledgeBase:
        return KnowledgeBase(id="kb-1", tenant_id="t", name="库",
                             creator_id=creator, shared_with=list(shared or []))

    def test_owner_admin_pass(self) -> None:
        kb = self._kb()
        for role in ("owner", "admin"):
            self.assertTrue(rbac.can_access_kb(rbac.AccessContext(user_id="u", tenant_id="t", tenant_role=role), kb))

    def test_contributor_and_shared(self) -> None:
        self.assertTrue(rbac.can_access_kb(
            rbac.AccessContext(user_id="alice", tenant_id="t", tenant_role="contributor"),
            self._kb(creator="alice")))
        self.assertTrue(rbac.can_access_kb(
            rbac.AccessContext(user_id="bob", tenant_id="t", tenant_role="contributor"),
            self._kb(shared=["bob"])))
        self.assertFalse(rbac.can_access_kb(
            rbac.AccessContext(user_id="zoe", tenant_id="t", tenant_role="contributor"),
            self._kb(creator="alice", shared=["bob"])))

    def test_viewer_follows_access_set(self) -> None:
        viewer = rbac.AccessContext(user_id="bob", tenant_id="t", tenant_role="viewer")
        self.assertTrue(rbac.can_access_kb(viewer, self._kb(shared=["bob"])))
        self.assertFalse(rbac.can_access_kb(viewer, self._kb(creator="alice")))

    def test_require_kb_access(self) -> None:
        kb = self._kb(creator="alice")
        zoe = rbac.AccessContext(user_id="zoe", tenant_id="t", tenant_role="viewer")
        with self.assertRaises(PermissionDeniedError) as exc:
            rbac.require_kb_access(zoe, kb)
        self.assertIn("cannot access kb kb-1", str(exc.exception))
        shared = self._kb(shared=["bob"])
        bob = rbac.AccessContext(user_id="bob", tenant_id="t", tenant_role="viewer")
        with self.assertRaises(PermissionDeniedError) as exc:
            rbac.require_kb_access(bob, shared, write=True)
        self.assertIn("read-only on kb kb-1", str(exc.exception))
        rbac.require_kb_access(rbac.AccessContext(user_id="alice", tenant_id="t", tenant_role="contributor"),
                               self._kb(creator="alice"), write=True)


if __name__ == "__main__":
    unittest.main()
