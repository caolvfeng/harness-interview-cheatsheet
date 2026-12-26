"""五种查询模式与上下文组装。

真实源码锚点
------------
- 真实 LightRAG 的查询模式在 ``lightrag/lightrag.py`` / ``lightrag/operate.py``：
  ``naive`` 纯向量片段召回；``local`` low-level 关键词 → 实体 → 一跳邻居 →
  实体 / 关系描述 + 相关片段；``global`` high-level 关键词 → 关系主题；
  ``hybrid`` 合并 local 与 global；``mix`` 再叠加 naive 片段。上下文预算裁剪在
  检索后按 token 上限执行。

mini 简化点
-----------
- 检索全部基于名称 / 关键词词覆盖与哈希向量余弦；每条证据带 ``entity`` /
  ``relation`` / ``chunk`` 来源标签；上下文按估算 token 预算裁剪、按 id 去重。
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional, Sequence

from .errors import QueryError, ValidationError
from .keywords import KeywordResult, extract_keywords
from .llm import LLMRole
from .prompts import (
    GLOBAL_GENERATION_PROMPT,
    HYBRID_GENERATION_PROMPT,
    LOCAL_GENERATION_PROMPT,
    MIX_GENERATION_PROMPT,
    NAIVE_GENERATION_PROMPT,
    render,
)
from .types import (
    QueryContext,
    QueryCost,
    QueryParam,
    QueryResult,
    SourceEntry,
    SourceKind,
    estimate_tokens,
)


class QueryMode(str, Enum):
    """查询模式枚举，对应真实侧 ``QueryParam.mode``。"""

    NAIVE = "naive"
    LOCAL = "local"
    GLOBAL = "global"
    HYBRID = "hybrid"
    MIX = "mix"


def _mode_names() -> List[str]:
    return sorted(m.value for m in QueryMode)


def _overlap(text: str, keywords: Sequence[str]) -> int:
    """关键词在文本中的命中数（子串口径，确定性）。"""
    low = text.lower()
    return sum(1 for kw in keywords if kw and kw in low)


def _entity_entry(node: Any, score: float) -> SourceEntry:
    return SourceEntry(
        kind=SourceKind.ENTITY,
        ref_id=node.name,
        text=f"[entity] {node.name} ({node.type}): {node.description}",
        score=round(score, 6),
    )


def _relation_entry(rel: Any, score: float) -> SourceEntry:
    kw = "/".join(rel.keywords)
    return SourceEntry(
        kind=SourceKind.RELATION,
        ref_id=f"{rel.src}->{rel.tgt}",
        text=f"[relation] {rel.src} --{kw}--> {rel.tgt}: {rel.description}",
        score=round(score, 6),
    )


def _chunk_entry(record: Dict[str, Any]) -> SourceEntry:
    return SourceEntry(
        kind=SourceKind.CHUNK,
        ref_id=record["id"],
        text=f"[chunk] {record['id']}: {record['text']}",
        score=record["score"],
    )


def build_naive_context(engine: Any, query: str, param: QueryParam) -> List[SourceEntry]:
    """naive 模式：仅 chunk 向量召回。"""
    hits = engine.vector.query(query, top_k=param.top_k, kind="chunk", threshold=param.min_score)
    return [_chunk_entry(h) for h in hits]


def build_local_context(
    engine: Any, keywords: KeywordResult, param: QueryParam
) -> List[SourceEntry]:
    """local 模式：low-level 关键词 → 种子实体 → 一跳邻居 → 关系描述 + 相关片段。"""
    entries: List[SourceEntry] = []
    seed_entities: List[Any] = []

    for name, node in sorted(engine.graph.nodes.items()):
        score = _overlap(node.name, keywords.low_level)
        if score > 0:
            seed_entities.append((score, node))
    seed_entities.sort(key=lambda item: (-item[0], item[1].name))
    seed_entities = seed_entities[: param.top_k]

    seen_entity: set[str] = set()
    for score, node in seed_entities:
        if node.name not in seen_entity:
            entries.append(_entity_entry(node, score))
            seen_entity.add(node.name)

    neighbor_names: List[str] = []
    for _, node in seed_entities:
        neighbor_names.extend(engine.graph.neighbors(node.name, k=1))
    for neighbor in sorted(set(neighbor_names))[: param.top_k]:
        node = engine.graph.get_node(neighbor)
        if node is not None and neighbor not in seen_entity:
            entries.append(_entity_entry(node, 0.5))
            seen_entity.add(neighbor)

    seen_rel: set[str] = set()
    for _, node in seed_entities:
        for rel in engine.graph.edges.values():
            if rel.src == node.name or rel.tgt == node.name:
                if rel.src not in seen_rel and rel.tgt not in seen_rel:
                    entries.append(_relation_entry(rel, 1.0))
                    seen_rel.add(rel.src)
                    seen_rel.add(rel.tgt)

    chunk_hits = engine.vector.query(
        " ".join(n.name for _, n in seed_entities),
        top_k=param.top_k,
        kind="chunk",
        threshold=param.min_score,
    )
    entries.extend(_chunk_entry(h) for h in chunk_hits)
    return entries


def build_global_context(
    engine: Any, keywords: KeywordResult, param: QueryParam
) -> List[SourceEntry]:
    """global 模式：high-level 关键词 → 关系主题 → 关系描述。"""
    entries: List[SourceEntry] = []
    scored: List[tuple[float, Any]] = []
    for rel in engine.graph.edges.values():
        haystack = " ".join([rel.src, rel.tgt, " ".join(rel.keywords), rel.description])
        score = _overlap(haystack, keywords.high_level)
        if score > 0:
            scored.append((float(score), rel))
    scored.sort(key=lambda item: (-item[0], item[1].src, item[1].tgt))
    for score, rel in scored[: param.top_k]:
        entries.append(_relation_entry(rel, score))
    return entries


def build_hybrid_context(
    engine: Any, keywords: KeywordResult, param: QueryParam
) -> List[SourceEntry]:
    """hybrid 模式：local + global 上下文合并（去重留给 assemble_context）。"""
    return build_local_context(engine, keywords, param) + build_global_context(
        engine, keywords, param
    )


def build_mix_context(
    engine: Any,
    query: str,
    keywords: KeywordResult,
    param: QueryParam,
) -> List[SourceEntry]:
    """mix 模式：hybrid 上下文 + naive chunk 向量召回。"""
    return build_hybrid_context(engine, keywords, param) + build_naive_context(
        engine, query, param
    )


def assemble_context(
    contexts: List[SourceEntry],
    max_total_tokens: int,
    top_k: Optional[int] = None,
) -> QueryContext:
    """合并去重并按 token 预算裁剪上下文。

    机制：同 ``kind:ref_id`` 只留第一条（高分优先）；按分数降序排列；逐条累加
    估算 token，超出预算的条目计入 ``dropped``。对应真实侧上下文预算裁剪。
    """
    if max_total_tokens <= 0:
        raise ValidationError("max_total_tokens must be positive")

    deduped: Dict[str, SourceEntry] = {}
    for entry in contexts:
        key = f"{entry.kind.value}:{entry.ref_id}"
        if key not in deduped:
            deduped[key] = entry
    ordered = sorted(deduped.values(), key=lambda e: (-e.score, e.ref_id, e.kind.value))
    if top_k is not None:
        ordered = ordered[:top_k]

    selected: List[SourceEntry] = []
    used = 0
    dropped = 0
    for entry in ordered:
        # 预算内保留；超预算计入 dropped。
        cost = estimate_tokens(entry.text)
        if used + cost <= max_total_tokens:
            selected.append(entry)
            used += cost
        else:
            dropped += 1
    sources = sorted(f"{e.kind.value}:{e.ref_id}" for e in selected)
    return QueryContext(
        contexts=selected,
        sources=sources,
        token_estimate=used,
        dropped=dropped,
    )


def render_context_block(contexts: List[SourceEntry]) -> str:
    """把上下文条目拼接为 prompt 正文块（每条一行，带来源标签）。"""
    return "\n".join(e.text for e in contexts)


def run_query(engine: Any, query: str, param: Optional[QueryParam] = None) -> QueryResult:
    """按模式检索并生成答案（mini 生成走 QUERY 角色脚本 LLM）。

    对应真实侧 ``aquery`` / ``query`` 主链路：关键词抽取 → 模式检索 → 上下文组装
    → prompt 渲染 → 生成；证据不足时置 ``insufficient`` 并返回拒答文案。
    """
    param = param or QueryParam()
    mode = param.mode.lower()
    if mode not in _mode_names():
        raise QueryError(f"unknown query mode: {mode}")

    keywords = extract_keywords(query, getattr(engine, "llm", None))

    if mode == QueryMode.NAIVE.value:
        # 纯向量路径。
        contexts = build_naive_context(engine, query, param)
    elif mode == QueryMode.LOCAL.value:
        contexts = build_local_context(engine, keywords, param)
    elif mode == QueryMode.GLOBAL.value:
        contexts = build_global_context(engine, keywords, param)
    elif mode == QueryMode.HYBRID.value:
        contexts = build_hybrid_context(engine, keywords, param)
    else:
        contexts = build_mix_context(engine, query, keywords, param)

    context = assemble_context(contexts, param.max_total_tokens, top_k=param.top_k)

    if not context.contexts:
        return QueryResult(
            answer="证据不足：上下文中没有可依据的材料。",
            mode=mode,
            context=context,
            cost=QueryCost(),
            sources=[],
            insufficient=True,
        )

    block = render_context_block(context.contexts)
    prompt = _build_generation_prompt(mode, block, query)
    answer = engine.llm.complete(LLMRole.QUERY, prompt) if getattr(engine, "llm", None) else ""
    if not answer.strip():
        answer = f"基于 {len(context.contexts)} 条证据回答：{query}"

    cost = QueryCost(
        prompt_tokens=estimate_tokens(prompt),
        response_tokens=estimate_tokens(answer),
        llm_calls=1,
        entities_hit=sum(1 for e in context.contexts if e.kind == SourceKind.ENTITY),
        relations_hit=sum(1 for e in context.contexts if e.kind == SourceKind.RELATION),
        chunks_hit=sum(1 for e in context.contexts if e.kind == SourceKind.CHUNK),
    )
    return QueryResult(
        answer=answer,
        mode=mode,
        context=context,
        cost=cost,
        sources=context.sources,
        insufficient=False,
    )


def _build_generation_prompt(mode: str, context_block: str, query: str) -> str:
    """按模式选择生成模板并渲染（对应真实侧各模式 generation prompt）。"""
    if mode == QueryMode.NAIVE.value:
        return render(NAIVE_GENERATION_PROMPT, chunk_context=context_block, query=query)
    if mode == QueryMode.LOCAL.value:
        return render(LOCAL_GENERATION_PROMPT, context_data=context_block, query=query)
    if mode == QueryMode.GLOBAL.value:
        return render(GLOBAL_GENERATION_PROMPT, relation_context=context_block, query=query)
    if mode == QueryMode.HYBRID.value:
        return render(
            HYBRID_GENERATION_PROMPT,
            local_context=context_block,
            global_context=context_block,
            query=query,
        )
    return render(
        MIX_GENERATION_PROMPT,
        local_context=context_block,
        global_context=context_block,
        chunk_context=context_block,
        query=query,
    )
