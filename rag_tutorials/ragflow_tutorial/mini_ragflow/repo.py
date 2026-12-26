# -*- coding: utf-8 -*-
"""mini_ragflow.repo —— 内存唯一数据源（仓储层）。

真实侧持久化在 MySQL/对象存储，访问入口在 `internal/dao`（GORM）与 `internal/service`；
mini 用 ``MemoryDB`` 复刻同样的对象关系与租户隔离语义：租户不匹配抛
``PermissionDeniedError``，资源不存在抛 ``NotFoundError``。
"""
from typing import Any, Optional

from .entities import (
    Chunk,
    Conversation,
    Document,
    Knowledgebase,
    Message,
    ModelConfig,
    Task,
    Tenant,
    new_id,
    parser_type_value,
)
from .errors import NotFoundError, PermissionDeniedError


class MemoryDB:
    """进程内仓储；所有状态挂在实例上，不使用模块级全局变量。"""

    def __init__(self) -> None:
        self._seq: dict[str, int] = {}
        self.tenants: dict[str, Tenant] = {}
        self.kbs: dict[str, Knowledgebase] = {}
        self.docs: dict[str, Document] = {}
        self.tasks: dict[str, Task] = {}
        self.chunks: dict[str, Chunk] = {}
        self.conversations: dict[str, Conversation] = {}
        self.models: dict[str, ModelConfig] = {}
        self.model_owners: dict[str, str] = {}
        self.doc_content: dict[str, str] = {}

    # ── 内部工具 ──────────────────────────────────────────────────────

    def _next_id(self, prefix: str) -> str:
        self._seq[prefix] = self._seq.get(prefix, 0) + 1
        return new_id(prefix, self._seq[prefix])

    def _require_tenant(self, tenant_id: str) -> Tenant:
        tenant = self.tenants.get(tenant_id)
        if tenant is None:
            raise NotFoundError(f"tenant not found: {tenant_id}")
        return tenant

    # ── 租户 ──────────────────────────────────────────────────────────

    def create_tenant(self, name: str) -> Tenant:
        tid = self._next_id("tenant")
        tenant = Tenant(id=tid, name=name, api_key=f"sk-{tid[6:]}-key")
        self.tenants[tid] = tenant
        return tenant

    # ── 知识库 ─────────────────────────────────────────────────────────

    def create_knowledgebase(
        self,
        tenant_id: str,
        name: str,
        description: str = "",
        chunk_method: str = "naive",
        parser_config: Optional[dict[str, Any]] = None,
        embedding_model: str = "bge-m3@local",
    ) -> Knowledgebase:
        self._require_tenant(tenant_id)
        kid = self._next_id("kb")
        kb = Knowledgebase(
            id=kid,
            tenant_id=tenant_id,
            name=name,
            description=description,
            chunk_method=chunk_method,
            parser_config=dict(parser_config or {}),
            embedding_model=embedding_model,
        )
        self.kbs[kid] = kb
        return kb

    def get_knowledgebase(self, kb_id: str, tenant_id: str) -> Knowledgebase:
        kb = self.kbs.get(kb_id)
        if kb is None:
            raise NotFoundError(f"knowledgebase not found: {kb_id}")
        if kb.tenant_id != tenant_id:
            raise PermissionDeniedError(f"knowledgebase {kb_id} belongs to another tenant")
        return kb

    def list_knowledgebases(self, tenant_id: str) -> list[Knowledgebase]:
        return [kb for kb in sorted(self.kbs.values(), key=lambda k: k.id) if kb.tenant_id == tenant_id]

    # ── 文档 ──────────────────────────────────────────────────────────

    def add_document(
        self,
        kb_id: str,
        tenant_id: str,
        name: str,
        content: str,
        type: str = "pdf",
        parser_id: Optional[str] = None,
        parser_config: Optional[dict[str, Any]] = None,
    ) -> Document:
        kb = self.get_knowledgebase(kb_id, tenant_id)
        pid = parser_type_value(parser_id or "naive")
        doc_id = self._next_id("doc")
        doc = Document(
            id=doc_id,
            kb_id=kb_id,
            tenant_id=tenant_id,
            name=name,
            type=type,
            size=len(content),
            parser_id=pid,
            parser_config=dict(parser_config or {}),
        )
        self.docs[doc_id] = doc
        self.doc_content[doc_id] = content
        kb.doc_num += 1
        return doc

    def get_document(self, doc_id: str, tenant_id: Optional[str] = None) -> Document:
        doc = self.docs.get(doc_id)
        if doc is None:
            raise NotFoundError(f"document not found: {doc_id}")
        if tenant_id is not None and doc.tenant_id != tenant_id:
            raise PermissionDeniedError(f"document {doc_id} belongs to another tenant")
        return doc

    def list_documents(self, kb_id: str, tenant_id: str) -> list[Document]:
        self.get_knowledgebase(kb_id, tenant_id)
        return [
            d for d in sorted(self.docs.values(), key=lambda d: d.id)
            if d.kb_id == kb_id and d.tenant_id == tenant_id
        ]

    def document_content(self, doc_id: str) -> str:
        if doc_id not in self.docs:
            raise NotFoundError(f"document not found: {doc_id}")
        return self.doc_content.get(doc_id, "")

    # ── 任务 ─────────────────────────────────────────────────────────

    def create_task(
        self,
        doc_id: str,
        from_page: int = 0,
        to_page: int = 100000000,
        task_type: str = "",
    ) -> Task:
        if doc_id not in self.docs:
            raise NotFoundError(f"document not found: {doc_id}")
        tid = self._next_id("task")
        task = Task(id=tid, doc_id=doc_id, task_type=task_type, from_page=from_page, to_page=to_page)
        self.tasks[tid] = task
        return task

    def get_task(self, task_id: str) -> Task:
        task = self.tasks.get(task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")
        return task

    def list_tasks(self, doc_id: str) -> list[Task]:
        return [t for t in sorted(self.tasks.values(), key=lambda t: t.id) if t.doc_id == doc_id]

    # ── 分块 ─────────────────────────────────────────────────────────

    def add_chunks(self, kb_id: str, doc_id: str, chunks: list[Chunk]) -> None:
        doc = self.get_document(doc_id)
        kb = self.kbs.get(kb_id)
        total_tokens = 0
        for chunk in chunks:
            self.chunks[chunk.id] = chunk
            total_tokens += chunk.tokens
        doc.chunk_count = len(chunks)
        doc.token_count = total_tokens
        if kb is not None:
            kb.chunk_num = sum(1 for c in self.chunks.values() if c.kb_id == kb_id)
            kb.token_num = sum(c.tokens for c in self.chunks.values() if c.kb_id == kb_id)

    def list_chunks(
        self,
        kb_id: Optional[str] = None,
        doc_id: Optional[str] = None,
        tenant_id: Optional[str] = None,
    ) -> list[Chunk]:
        result: list[Chunk] = []
        for chunk in sorted(self.chunks.values(), key=lambda c: c.id):
            if kb_id is not None and chunk.kb_id != kb_id:
                continue
            if doc_id is not None and chunk.doc_id != doc_id:
                continue
            if tenant_id is not None:
                doc = self.docs.get(chunk.doc_id)
                if doc is None or doc.tenant_id != tenant_id:
                    continue
            result.append(chunk)
        return result

    def delete_chunks(self, doc_id: str) -> None:
        doomed = [cid for cid, c in self.chunks.items() if c.doc_id == doc_id]
        for cid in doomed:
            self.chunks.pop(cid, None)
        doc = self.docs.get(doc_id)
        if doc is not None:
            doc.chunk_count = 0
            doc.token_count = 0
        kb = self.kbs.get(doc.kb_id) if doc else None
        if kb is not None:
            kb.chunk_num = sum(1 for c in self.chunks.values() if c.kb_id == kb.id)
            kb.token_num = sum(c.tokens for c in self.chunks.values() if c.kb_id == kb.id)

    # ── 会话 ─────────────────────────────────────────────────────────

    def create_conversation(self, tenant_id: str, kb_ids: list[str], dialog_id: str = "default") -> Conversation:
        self._require_tenant(tenant_id)
        conv_id = self._next_id("conv")
        conv = Conversation(id=conv_id, tenant_id=tenant_id, kb_ids=list(kb_ids), dialog_id=dialog_id)
        self.conversations[conv_id] = conv
        return conv

    def get_conversation(self, conv_id: str) -> Conversation:
        conv = self.conversations.get(conv_id)
        if conv is None:
            raise NotFoundError(f"conversation not found: {conv_id}")
        return conv

    def append_message(self, conv_id: str, message: Message) -> None:
        self.get_conversation(conv_id).messages.append(message)

    # ── 模型注册 ──────────────────────────────────────────────────────

    def register_model(
        self,
        tenant_id: str,
        provider: str,
        model_name: str,
        kind: str = "chat",
        api_key: str = "",
        base_url: str = "",
        version: str = "v1",
    ) -> ModelConfig:
        self._require_tenant(tenant_id)
        model_id = self._next_id("model")
        cfg = ModelConfig(
            model_id=model_id,
            provider=provider,
            model_name=model_name,
            kind=kind,
            api_key=api_key,
            base_url=base_url,
            version=version,
        )
        self.models[model_id] = cfg
        self.model_owners[model_id] = tenant_id
        return cfg

    def list_models(self, tenant_id: str) -> list[ModelConfig]:
        return [
            m for m in sorted(self.models.values(), key=lambda m: m.model_id)
            if self.model_owners.get(m.model_id) == tenant_id
        ]

    def get_model(self, model_id: str) -> ModelConfig:
        cfg = self.models.get(model_id)
        if cfg is None:
            raise NotFoundError(f"model not found: {model_id}")
        return cfg

    # ── 统计 ─────────────────────────────────────────────────────────

    def stats(self) -> dict[str, int]:
        return {
            "tenants": len(self.tenants),
            "kbs": len(self.kbs),
            "docs": len(self.docs),
            "tasks": len(self.tasks),
            "chunks": len(self.chunks),
            "conversations": len(self.conversations),
            "models": len(self.models),
        }
