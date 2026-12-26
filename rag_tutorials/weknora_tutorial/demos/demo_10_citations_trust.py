# -*- coding: utf-8 -*-
"""第 10 章 引用与可信回答 —— ``chunk://`` 句柄引用、引用条目字段、证据为空阈值拒答、
证据不足判定。

真实锚点：
- 引用结构 KnowledgeReferences：``internal/types/search.go#L159-L215``；
- 引用拼装：``internal/application/service/chat_pipeline/references.go#L38-L75``；
- 句柄协议 chunk:///url:///doc:///kb://：``internal/modelcontext/citations.go#L15-L54``；
- 兜底话术：``config/prompt_templates/fallback.yaml#L84``。
mini 模块：mini_weknora/retrieval.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import RetrievalConfig, answer_with_evidence, format_citations, retrieve, understand_query


def main() -> None:
    fx = S.build_fixture()
    model = S.make_scripted_model()

    print(S.section("10.1 有证据：检索命中并生成带句柄引用的回答"))
    plan = understand_query("住宿和餐补标准", [])
    hits = retrieve(fx.index, fx.embedder, plan, RetrievalConfig(top_k=5))
    citations = format_citations(hits)
    print(S.kv("citations", citations))
    result = answer_with_evidence(model, "住宿和餐补标准", hits, RetrievalConfig())
    print(S.kv("answer", result["answer"]))
    print(S.kv("used_chunks", result["used_chunks"]))
    print(S.kv("refused", result["refused"]))

    print(S.section("10.2 证据为空：阈值拒答（不编造）"))
    empty_plan = understand_query("星际航行报销补贴", [])
    empty_hits = retrieve(fx.index, fx.embedder, empty_plan, RetrievalConfig(min_score=0.99))
    print(S.kv("empty_hit_count", len(empty_hits)))
    refused = answer_with_evidence(model, "星际航行报销补贴", empty_hits, RetrievalConfig())
    print(S.kv("answer", refused["answer"]))
    print(S.kv("citations", refused["citations"]))
    print(S.kv("refused", refused["refused"]))

    print(S.section("10.3 句柄字段口径（mini 镜像真实协议）"))
    if citations:
        first = citations[0]
        print(S.kv("handle_sample", {"handle": first["handle"], "index": first["index"],
                                     "kb_id": first["kb_id"], "doc_id": first["doc_id"],
                                     "chunk_id": first["chunk_id"], "score": round(first["score"], 6)}))
        handles = sorted(c["handle"] for c in citations)
        print(S.kv("unique_handles", len(handles) == len(set(handles))))
        print(S.kv("note", "index 仅用于终端排版；handle 才是协议镜像，对齐真实 chunk://N"))

    print(S.section("10.4 阈值口径与兜底话术"))
    print(S.kv("refusal_rule", "证据为空或分数低于 min_score 时拒答，不编造；兜底话术见 fallback.yaml#L84"))


if __name__ == "__main__":
    main()
