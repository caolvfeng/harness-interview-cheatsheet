"""RAG 问答服务：会话管理、多轮追问改写、检索回答。

真实源码锚点
------------
- 会话 / 消息：``internal/types/chat.go``、``internal/types/message.go#L473-L540``；
  多轮历史拼装在 ``internal/application/service/chat_pipeline/``。
- 追问改写对应真实侧的历史感知查询构造（上下文拼接后送模型）。

mini 简化点
-----------
- 不做流式 SSE 输出；``ask`` 一次性返回 answer / citations / used_chunks / refused / plan。
- 历史只保留最近若干轮进 prompt（mini 用全量，受 max_prompt_chars 截断）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .embedding import HashEmbedding
from .entities import Message, Session
from .errors import NotFoundError
from .index import HybridIndex
from .retrieval import QueryPlan, RetrievalConfig, answer_with_evidence, retrieve, understand_query
from .store import MemoryStore


@dataclass
class RagSession:
    """会话视图（与实体 Session 对齐，附历史消息）。"""

    session: Session
    messages: List[Message]

    @property
    def id(self) -> str:
        return self.session.id


class RagService:
    """标准 RAG 问答编排。"""

    def __init__(
        self,
        store: MemoryStore,
        index: HybridIndex,
        embedder: HashEmbedding,
        retriever_cfg: RetrievalConfig,
        model: Any,
    ) -> None:
        self.store = store
        self.index = index
        self.embedder = embedder
        self.config = retriever_cfg
        self.model = model

    # -- 会话 ---------------------------------------------------------------
    def create_session(self, tenant_id: str, user_id: str, kb_ids: List[str], title: str = "") -> RagSession:
        session = self.store.create_session(tenant_id, user_id, kb_ids, title)
        return RagSession(session=session, messages=[])

    def add_message(self, session: Session, role: str, content: str, **meta: Any) -> Message:
        self.store.get_session(session.tenant_id, session.id)
        msg = Message(
            id=f"msg-{self._msg_seq(session)}",
            session_id=session.id,
            role=role,
            content=content,
            citations=meta.get("citations", []),
            query_plan=meta.get("query_plan"),
            is_fallback=meta.get("is_fallback", False),
        )
        self.store.add_message(msg)
        return msg

    def _msg_seq(self, session: Session) -> int:
        return len(self.store.list_messages(session.tenant_id, session.id)) + 1

    def rewrite_followup(self, query: str, history: List[Dict[str, str]]) -> str:
        """结合历史改写追问（复用 ``understand_query`` 的代词消解）。"""
        return understand_query(query, history).rewritten

    # -- 主链路 -------------------------------------------------------------
    def ask(self, tenant_id: str, session_id: str, question: str) -> Dict[str, Any]:
        session = self.store.get_session(tenant_id, session_id)
        history = [
            {"role": m.role, "content": m.content}
            for m in self.store.list_messages(tenant_id, session.id)
        ]
        plan: QueryPlan = understand_query(question, history)
        self.add_message(session, "user", question, query_plan=plan.__dict__)

        filters: Dict[str, Any] = {"tenant_id": tenant_id}
        if session.kb_ids:
            filters["kb_ids"] = session.kb_ids
        hits = retrieve(self.index, self.embedder, plan, self.config, filters=filters)
        result = answer_with_evidence(self.model, question, hits, self.config)

        self.add_message(
            session,
            "assistant",
            result["answer"],
            citations=result["citations"],
            is_fallback=result["refused"],
        )
        return {
            "answer": result["answer"],
            "citations": result["citations"],
            "used_chunks": result["used_chunks"],
            "refused": result["refused"],
            "query_plan": plan.__dict__,
        }
