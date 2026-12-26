"""检索链路：查询理解 → 并行检索 → RRF → 重排 → 拼 prompt → 带证据回答。

真实源码锚点
------------
- 查询理解 / 改写 / 历史复用：``internal/application/service/chat_pipeline/`` 下
  查询构造与引用拼装；检索并行见 ``search.go``，融合合并见 ``merge.go``。
- 引用结构对应 ``internal/types/message.go`` 的 ``KnowledgeReferences``。

mini 简化点
-----------
- 检索三路中只保留 keyword + vector；rerank 用词法重排器；阈值过滤 min_score。
- 本模块是 RAG / Agent / Wiki 三种模式共用的底座（见第 15 章）：
  ``answer_with_evidence`` 被三类编排复用。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from .embedding import HashEmbedding, LexicalReranker, tokenize
from .errors import ValidationError


@dataclass
class RetrievalConfig:
    """检索配置。"""

    top_k: int = 5
    use_rerank: bool = True
    min_score: float = 0.0
    rrf_k: int = 60
    max_prompt_chars: int = 2000


@dataclass
class RetrievedChunk:
    """检索命中的一条证据。"""

    chunk_id: str
    kb_id: str
    knowledge_id: str
    text: str
    score: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    parent_id: str = ""


@dataclass
class QueryPlan:
    """查询理解结果：原始查询、改写、关键词、扩展串。"""

    raw: str
    rewritten: str = ""
    keywords: List[str] = field(default_factory=list)
    expanded: str = ""


_PRONOUNS = {"它", "他", "她", "这个", "那个", "该项", "该文件", "这个文件"}


def understand_query(query: str, history: Optional[List[Dict[str, str]]] = None) -> QueryPlan:
    """查询理解：代词 / 省略追问结合历史做简单改写，抽取关键词。"""
    history = history or []
    rewritten = query.strip()
    if any(pron in query for pron in _PRONOUNS) and history:
        last = next((h for h in reversed(history) if h.get("role") == "user"), None)
        if last:
            rewritten = f"{last.get('content', '')} {query.strip()}".strip()
    keywords = list(dict.fromkeys(tokenize(rewritten)))
    expanded = " ".join([rewritten] + keywords)
    return QueryPlan(raw=query.strip(), rewritten=rewritten, keywords=keywords, expanded=expanded)


def retrieve(
    index: Any,
    embedder: HashEmbedding,
    plan: QueryPlan,
    config: RetrievalConfig,
    filters: Optional[Dict[str, Any]] = None,
) -> List[RetrievedChunk]:
    """并行检索（keyword + vector）→ RRF → 可选词法重排 → 阈值过滤。"""
    vector = embedder.embed(plan.expanded)
    keyword_hits = index.search_keyword(plan.rewritten, top_k=config.top_k, filters=filters)
    vector_hits = index.search_vector(vector, top_k=config.top_k, filters=filters)
    fused = index.rrf_fuse([keyword_hits, vector_hits], k=config.rrf_k)

    if config.use_rerank and fused:
        texts = [h["text"] for h in fused]
        reranker = LexicalReranker()
        scores = reranker.rerank(plan.rewritten, texts)
        # 按位置回填：重排分的 idx 即 fused 中的下标，避免相等记录互相串分。
        by_pos = {idx: score for score, idx in scores}
        for pos, hit in enumerate(fused):
            hit["score"] += by_pos.get(pos, 0.0)

    hits = [h for h in fused if h["score"] >= config.min_score][: config.top_k]
    return [
        RetrievedChunk(
            chunk_id=h["id"],
            kb_id=h["kb_id"],
            knowledge_id=h["metadata"].get("knowledge_id", ""),
            text=h["text"],
            score=round(h["score"], 6),
            metadata=h["metadata"],
            parent_id=h.get("parent_id", ""),
        )
        for h in hits
    ]


def build_prompt(question: str, hits: Sequence[RetrievedChunk], max_chars: int) -> str:
    """拼 RAG prompt：带 ``[1] [2]`` 编号与「资料不足时回答未找到」指令。"""
    context_parts: List[str] = []
    used_chars = 0
    for idx, hit in enumerate(hits, start=1):
        piece = f"[{idx}] {hit.text}"
        if used_chars + len(piece) > max_chars:
            break
        context_parts.append(piece)
        used_chars += len(piece)
    context = "\n".join(context_parts)
    return (
        "依据下列资料回答问题；资料不足时明确回答「未找到相关资料」，不要编造。\n"
        f"资料：\n{context}\n\n问题：{question}"
    )


def format_citations(hits: Sequence[RetrievedChunk]) -> List[Dict[str, Any]]:
    """把命中转成引用条目。

    真实侧使用句柄协议：``chunk://N`` / ``url://N`` / ``doc://N`` / ``kb://N``
    （``internal/modelcontext/citations.go#L15-L54``），模型在答案里写
    ``<ref id="chunk://N"/>``，生成后由公共输出层展开为 ``<kb/>`` / ``<web/>``。
    mini 简化镜像：``handle`` 为 ``chunk://<chunk_id>``；``index`` 仅用于终端排版，
    不是真实协议编号。
    """
    return [
        {
            "index": idx,
            "handle": f"chunk://{hit.chunk_id}",
            "kb_id": hit.kb_id,
            "doc_id": hit.knowledge_id,
            "chunk_id": hit.chunk_id,
            "score": round(hit.score, 6),
        }
        for idx, hit in enumerate(hits, start=1)
    ]


def answer_with_evidence(
    model: Any,
    question: str,
    hits: Sequence[RetrievedChunk],
    config: RetrievalConfig,
) -> Dict[str, Any]:
    """三模式共用的统一回答入口：证据为空则拒答，否则带证据生成答案。

    ``model`` 需提供 ``respond(prompt, evidence)`` 或 ``call(kind, prompt, evidence)``。
    """
    citations = format_citations(hits)
    if not hits:
        return {
            "answer": "未找到相关资料，无法回答该问题。",
            "citations": [],
            "used_chunks": 0,
            "refused": True,
        }
    evidence = [hit.text for hit in hits]
    prompt = build_prompt(question, hits, config.max_prompt_chars)
    if hasattr(model, "respond"):
        answer = model.respond(prompt, evidence)
    elif hasattr(model, "call"):
        answer = model.call("chat", prompt, evidence)
    else:
        raise ValidationError("model must expose respond() or call()")
    return {
        "answer": answer,
        "citations": citations,
        "used_chunks": len(hits),
        "refused": False,
    }
