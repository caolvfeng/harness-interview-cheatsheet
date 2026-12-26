# -*- coding: utf-8 -*-
"""mini_ragflow.dialog —— 对话服务：检索问答、引用溯源、多轮改写、拒答。

真实侧对话服务在 `internal/service`（会话管理、检索组装、prompt 渲染、引用 reference、
拒答阈值）；mini 复刻「检索 → 阈值判断 → 模型生成 → 引用标注 → 落历史」闭环。
"""
import re
from dataclasses import dataclass, field
from typing import Any, Iterator, Optional

from .entities import Chunk, Message
from .llm import PROMPT_TEMPLATES, render_prompt
from .retrieval import hybrid_search

REFUSAL_TEXT = "抱歉，知识库中未找到与该问题相关的依据，无法回答。"
_PRONOUNS = ("它", "这个", "那个", "上述", "呢")
_ID_RE = re.compile(r"\[ID:(\d+)\]")


@dataclass
class Citation:
    """单条引用：命中分块定位与分数。"""

    chunk_id: str
    doc_name: str
    page_num: int
    content: str
    score: float


@dataclass
class Answer:
    """问答答案：文本、引用、拒答标记与改写后的查询。"""

    text: str
    citations: list[Citation] = field(default_factory=list)
    refused: bool = False
    rewritten_query: str = ""
    hits: int = 0
    question: str = ""


class DialogService:
    """对话服务：绑定仓储、引擎与模型，可按知识库范围问答。"""

    def __init__(self, db: Any, engine: Any, model: Any, kb_ids: Optional[list[str]] = None) -> None:
        self.db = db
        self.engine = engine
        self.model = model
        self.kb_ids = list(kb_ids or [])

    # ── 会话 ─────────────────────────────────────────────────────────

    def create_conversation(self, tenant_id: str, kb_ids: list[str]) -> Any:
        return self.db.create_conversation(tenant_id, kb_ids)

    # ── 多轮改写 ──────────────────────────────────────────────────────

    def rewrite(self, question: str, history: list[Message]) -> str:
        """含指代词且历史存在上一轮主题时，把上一轮问题词拼回当前问题。"""
        if not any(p in question for p in _PRONOUNS) or not history:
            return question
        last_user = next((m.content for m in reversed(history) if m.role == "user"), "")
        if not last_user:
            return question
        return f"{last_user}；{question}"

    # ── Prompt 组装 ───────────────────────────────────────────────────

    def build_prompt(self, question: str, hits: list[Chunk]) -> list[dict]:
        context_lines = []
        for idx, chunk in enumerate(hits):
            context_lines.append(f"[ID:{idx}] {chunk.doc_name}(p{chunk.page_num}): {chunk.content}")
        context = "\n".join(context_lines) if context_lines else "（无相关内容）"
        prompt = render_prompt(PROMPT_TEMPLATES["qa_ragflow"], context=context, question=question)
        return [
            {"role": "system", "content": "你是 RAGFlow 问答助手。"},
            {"role": "user", "content": prompt},
        ]

    # ── 引用提取 ──────────────────────────────────────────────────────

    @staticmethod
    def _extract_citations(answer: str, hits: list[Chunk], scores: list[float]) -> list[Citation]:
        referenced: list[int] = []
        for match in _ID_RE.finditer(answer):
            idx = int(match.group(1))
            if 0 <= idx < len(hits) and idx not in referenced:
                referenced.append(idx)
        if not referenced:
            referenced = list(range(len(hits)))
        citations: list[Citation] = []
        for idx in referenced:
            chunk = hits[idx]
            score = scores[idx] if idx < len(scores) else 0.0
            citations.append(
                Citation(
                    chunk_id=chunk.id,
                    doc_name=chunk.doc_name,
                    page_num=chunk.page_num,
                    content=chunk.content,
                    score=score,
                )
            )
        return citations

    # ── 主流程 ──────────────────────────────────────────────────────

    def ask(
        self,
        conversation_id: str,
        question: str,
        kb_ids: Optional[list[str]] = None,
        top_k: int = 5,
        similarity_threshold: float = 0.15,
        rerank: bool = False,
        stream: bool = False,
    ) -> Answer:
        conv = self.db.get_conversation(conversation_id)
        kb_scope = kb_ids if kb_ids is not None else self.kb_ids
        rewritten = self.rewrite(question, conv.messages)

        result = hybrid_search(
            self.engine,
            rewritten,
            kb_scope,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            rerank=rerank,
        )
        hits, scores = result.chunks, result.scores

        if not hits or (scores and scores[0] < similarity_threshold):
            answer = Answer(text=REFUSAL_TEXT, refused=True, rewritten_query=rewritten, hits=len(hits), question=question)
            self.db.append_message(conv.id, Message(role="user", content=question))
            self.db.append_message(conv.id, Message(role="assistant", content=answer.text))
            return answer

        messages = self.build_prompt(question, hits)
        if stream:
            text = "".join(self.model.stream(messages))
        else:
            text = self.model.chat(messages)
        citations = self._extract_citations(text, hits, scores)

        self.db.append_message(conv.id, Message(role="user", content=question))
        self.db.append_message(
            conv.id,
            Message(role="assistant", content=text, reference=[vars(c) for c in citations]),
        )
        return Answer(
            text=text,
            citations=citations,
            refused=False,
            rewritten_query=rewritten,
            hits=len(hits),
            question=question,
        )

    def stream_answer(
        self,
        conversation_id: str,
        question: str,
        kb_ids: Optional[list[str]] = None,
        top_k: int = 5,
        similarity_threshold: float = 0.15,
        rerank: bool = False,
    ) -> Iterator[str]:
        """流式产出答案文本片段（先完成检索与拒答判断，再逐段产出）。"""
        conv = self.db.get_conversation(conversation_id)
        kb_scope = kb_ids if kb_ids is not None else self.kb_ids
        rewritten = self.rewrite(question, conv.messages)
        result = hybrid_search(
            self.engine, rewritten, kb_scope, top_k=top_k,
            similarity_threshold=similarity_threshold, rerank=rerank,
        )
        if not result.chunks or (result.scores and result.scores[0] < similarity_threshold):
            yield REFUSAL_TEXT
            return
        messages = self.build_prompt(question, result.chunks)
        yield from self.model.stream(messages)
