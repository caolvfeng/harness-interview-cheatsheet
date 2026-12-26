"""内存多租户存储。

真实源码锚点
------------
- Go 侧为 GORM + PostgreSQL / ParadeDB，仓储在 ``internal/application/repository/``，
  跨租户隔离靠 ``tenant_id`` 列 + 查询过滤；实体字段见 ``internal/types/*.go``。

mini 简化点
-----------
- 全部数据驻留内存 dict，进程结束即丢失；不做 SQL、不做外键约束。
- 所有按 id 取的方法签名都带 ``tenant_id``；跨租户访问统一抛
  :class:`NotFoundError`（不泄漏目标在别的租户存在）。
- ID 用内部计数器（``tenant-1``、``kb-1``、``doc-1``、``chk-0001``、
  ``sess-1``、``msg-1``、``wiki-1``、``v1``），确定性、跨机一致。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .entities import (
    Chunk,
    DataSourceConfig,
    Knowledge,
    KnowledgeBase,
    MemoryItem,
    Message,
    Session,
    Tenant,
    TenantMember,
    User,
    WikiPage,
    WikiVersion,
)
from .errors import ConflictError, NotFoundError


class MemoryStore:
    """内存实现的多租户仓储，供 RAG / Agent / Wiki / 同步链路共用。"""

    def __init__(self) -> None:
        self._counters: Dict[str, int] = {}
        self.tenants: Dict[str, Tenant] = {}
        self.users: Dict[str, User] = {}
        self.members: Dict[tuple[str, str], TenantMember] = {}
        self.kbs: Dict[str, KnowledgeBase] = {}
        self.knowledge: Dict[str, Knowledge] = {}
        self.chunks: Dict[str, Chunk] = {}
        self.sessions: Dict[str, Session] = {}
        self.messages: Dict[str, List[Message]] = {}
        self.wiki_pages: Dict[str, WikiPage] = {}
        self.wiki_versions: Dict[str, List[WikiVersion]] = {}
        self.datasources: Dict[str, DataSourceConfig] = {}
        self.memory: Dict[str, MemoryItem] = {}

    # -- 内部工具 -----------------------------------------------------------
    def _next(self, kind: str) -> str:
        self._counters[kind] = self._counters.get(kind, 0) + 1
        return f"{kind}-{self._counters[kind]}"

    def _seq(self, kind: str) -> int:
        self._counters[kind] = self._counters.get(kind, 0) + 1
        return self._counters[kind]

    def _require_tenant(self, tenant_id: str) -> Tenant:
        tenant = self.tenants.get(tenant_id)
        if tenant is None:
            raise NotFoundError(f"tenant {tenant_id} not found")
        return tenant

    # -- 租户 / 用户 / 成员 -------------------------------------------------
    def create_tenant(self, name: str, description: str = "") -> Tenant:
        tid = self._next("tenant")
        tenant = Tenant(id=tid, name=name, description=description, created_seq=self._seq("seq"))
        self.tenants[tid] = tenant
        return tenant

    def get_tenant(self, tenant_id: str) -> Tenant:
        self._require_tenant(tenant_id)
        return self.tenants[tenant_id]

    def list_tenants(self) -> List[Tenant]:
        return list(self.tenants.values())

    def create_user(self, name: str, email: str = "", org_role: str = "viewer") -> User:
        uid = self._next("user")
        user = User(id=uid, name=name, email=email, org_role=org_role)
        self.users[uid] = user
        return user

    def get_user(self, user_id: str) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise NotFoundError(f"user {user_id} not found")
        return user

    def add_member(self, tenant_id: str, user_id: str, role: str) -> TenantMember:
        self._require_tenant(tenant_id)
        self.get_user(user_id)
        key = (tenant_id, user_id)
        member = TenantMember(user_id=user_id, tenant_id=tenant_id, role=role)
        self.members[key] = member
        return member

    def get_member(self, tenant_id: str, user_id: str) -> TenantMember:
        member = self.members.get((tenant_id, user_id))
        if member is None:
            raise NotFoundError(f"member of user {user_id} in tenant {tenant_id} not found")
        return member

    # -- 知识库 -------------------------------------------------------------
    def create_kb(
        self,
        tenant_id: str,
        name: str,
        kb_type: str,
        description: str = "",
        creator_id: str = "",
        embedding_model_id: str = "",
    ) -> KnowledgeBase:
        self._require_tenant(tenant_id)
        kid = self._next("kb")
        kb = KnowledgeBase(
            id=kid,
            tenant_id=tenant_id,
            name=name,
            type=kb_type,
            description=description,
            creator_id=creator_id,
            embedding_model_id=embedding_model_id,
            created_seq=self._seq("seq"),
        )
        self.kbs[kid] = kb
        return kb

    def get_kb(self, tenant_id: str, kb_id: str) -> KnowledgeBase:
        kb = self.kbs.get(kb_id)
        if kb is None or kb.tenant_id != tenant_id:
            raise NotFoundError(f"kb {kb_id} not found")
        return kb

    def list_kbs(self, tenant_id: str) -> List[KnowledgeBase]:
        self._require_tenant(tenant_id)
        return [kb for kb in self.kbs.values() if kb.tenant_id == tenant_id]

    def share_kb(self, tenant_id: str, kb_id: str, user_id: str) -> None:
        kb = self.get_kb(tenant_id, kb_id)
        if user_id not in kb.shared_with:
            kb.shared_with.append(user_id)

    # -- 知识文档 / 分块 ----------------------------------------------------
    def create_knowledge(
        self,
        tenant_id: str,
        kb_id: str,
        name: str,
        source_type: str = "upload",
        source_ref: str = "",
    ) -> Knowledge:
        kb = self.get_kb(tenant_id, kb_id)
        kid = self._next("doc")
        knowledge = Knowledge(
            id=kid,
            tenant_id=tenant_id,
            kb_id=kb.id,
            name=name,
            source_type=source_type,
            source_ref=source_ref,
            created_seq=self._seq("seq"),
        )
        self.knowledge[kid] = knowledge
        return knowledge

    def get_knowledge(self, tenant_id: str, knowledge_id: str) -> Knowledge:
        item = self.knowledge.get(knowledge_id)
        if item is None or item.tenant_id != tenant_id:
            raise NotFoundError(f"knowledge {knowledge_id} not found")
        return item

    def list_knowledge(self, tenant_id: str, kb_id: Optional[str] = None) -> List[Knowledge]:
        self._require_tenant(tenant_id)
        out = [k for k in self.knowledge.values() if k.tenant_id == tenant_id]
        if kb_id is not None:
            out = [k for k in out if k.kb_id == kb_id]
        return out

    def mark_knowledge_deleted(self, tenant_id: str, knowledge_id: str) -> None:
        item = self.get_knowledge(tenant_id, knowledge_id)
        item.deleted = True

    def add_chunk(self, chunk: Chunk) -> Chunk:
        if chunk.id in self.chunks:
            raise ConflictError(f"chunk {chunk.id} already exists")
        self.chunks[chunk.id] = chunk
        return chunk

    def get_chunk(self, tenant_id: str, chunk_id: str) -> Chunk:
        chunk = self.chunks.get(chunk_id)
        if chunk is None or chunk.tenant_id != tenant_id:
            raise NotFoundError(f"chunk {chunk_id} not found")
        return chunk

    def list_chunks(self, tenant_id: str, kb_id: Optional[str] = None) -> List[Chunk]:
        self._require_tenant(tenant_id)
        out = [c for c in self.chunks.values() if c.tenant_id == tenant_id]
        if kb_id is not None:
            out = [c for c in out if c.kb_id == kb_id]
        return out

    # -- 会话 / 消息 --------------------------------------------------------
    def create_session(
        self,
        tenant_id: str,
        user_id: str,
        kb_ids: List[str],
        title: str = "",
    ) -> Session:
        self._require_tenant(tenant_id)
        sid = self._next("sess")
        session = Session(
            id=sid,
            tenant_id=tenant_id,
            user_id=user_id,
            kb_ids=list(kb_ids),
            title=title,
            created_seq=self._seq("seq"),
        )
        self.sessions[sid] = session
        self.messages[sid] = []
        return session

    def get_session(self, tenant_id: str, session_id: str) -> Session:
        session = self.sessions.get(session_id)
        if session is None or session.tenant_id != tenant_id:
            raise NotFoundError(f"session {session_id} not found")
        return session

    def add_message(self, message: Message) -> Message:
        if message.session_id not in self.messages:
            raise NotFoundError(f"session {message.session_id} not found")
        self.messages[message.session_id].append(message)
        return message

    def list_messages(self, tenant_id: str, session_id: str) -> List[Message]:
        self.get_session(tenant_id, session_id)
        return list(self.messages.get(session_id, []))

    # -- Wiki ---------------------------------------------------------------
    def add_wiki_page(self, page: WikiPage) -> WikiPage:
        if page.id in self.wiki_pages:
            raise ConflictError(f"wiki page {page.id} already exists")
        self.wiki_pages[page.id] = page
        self.wiki_versions.setdefault(page.id, [])
        return page

    def save_wiki_version(self, page_id: str, markdown: str, note: str = "") -> WikiVersion:
        page = self.wiki_pages.get(page_id)
        if page is None:
            raise NotFoundError(f"wiki page {page_id} not found")
        version = WikiVersion(
            page_id=page_id,
            version=len(self.wiki_versions.get(page_id, [])) + 1,
            markdown=markdown,
            note=note,
            created_seq=self._seq("seq"),
        )
        self.wiki_versions.setdefault(page_id, []).append(version)
        return version

    def get_wiki_page(self, tenant_id: str, page_id: str) -> WikiPage:
        page = self.wiki_pages.get(page_id)
        if page is None or page.tenant_id != tenant_id:
            raise NotFoundError(f"wiki page {page_id} not found")
        return page

    def list_wiki_pages(self, tenant_id: str, kb_id: Optional[str] = None) -> List[WikiPage]:
        self._require_tenant(tenant_id)
        out = [p for p in self.wiki_pages.values() if p.tenant_id == tenant_id]
        if kb_id is not None:
            out = [p for p in out if p.kb_id == kb_id]
        return out

    def list_wiki_versions(self, page_id: str) -> List[WikiVersion]:
        return list(self.wiki_versions.get(page_id, []))

    # -- 数据源 -------------------------------------------------------------
    def save_datasource(self, config: DataSourceConfig) -> DataSourceConfig:
        self.datasources[config.id] = config
        return config

    def get_datasource(self, tenant_id: str, ds_id: str) -> DataSourceConfig:
        ds = self.datasources.get(ds_id)
        if ds is None or ds.tenant_id != tenant_id:
            raise NotFoundError(f"datasource {ds_id} not found")
        return ds

    def list_datasources(self, tenant_id: str) -> List[DataSourceConfig]:
        self._require_tenant(tenant_id)
        return [d for d in self.datasources.values() if d.tenant_id == tenant_id]

    # -- 长期记忆 -----------------------------------------------------------
    def add_memory(self, item: MemoryItem) -> MemoryItem:
        self.memory[item.id] = item
        return item

    def get_memory(self, tenant_id: str, memory_id: str) -> MemoryItem:
        item = self.memory.get(memory_id)
        if item is None or item.tenant_id != tenant_id:
            raise NotFoundError(f"memory {memory_id} not found")
        return item

    def list_memory(self, tenant_id: str, status: Optional[str] = None) -> List[MemoryItem]:
        self._require_tenant(tenant_id)
        out = [m for m in self.memory.values() if m.tenant_id == tenant_id]
        if status is not None:
            out = [m for m in out if m.status == status]
        return out
