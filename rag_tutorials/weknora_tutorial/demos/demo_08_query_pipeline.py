# -*- coding: utf-8 -*-
"""第 8 章 查询链路 —— 查询理解 → 并行检索（关键词+向量）→ RRF 融合 → 词法重排 →
拼 prompt → 脚本模型流式分段产出，打印每一步中间产物。

真实锚点：
- 查询主链路：``internal/application/service/session_knowledge_qa.go#L25-L80``；
- 查询理解/改写：``internal/application/service/chat_pipeline/query_understand.go#L66-L125``；
- 并行检索：``internal/application/service/chat_pipeline/search_parallel.go#L108-L155``；
- 重排：``internal/application/service/chat_pipeline/rerank.go#L40-L110``；
- 流式产出：``internal/application/service/chat_pipeline/chat_completion_stream.go#L84-L91``。
mini 模块：mini_weknora/{retrieval,dialog,catalog}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import RetrievalConfig, understand_query, retrieve, build_prompt


def main() -> None:
    fx = S.build_fixture()
    rag = S.make_rag_service(fx.store, fx.index, fx.embedder)
    config = RetrievalConfig(top_k=5, use_rerank=True, min_score=0.0, rrf_k=60)

    question = "三单匹配是什么流程"
    print(S.section("8.1 查询理解（understand_query）"))
    plan = understand_query(question, [])
    print(S.kv("plan", {"raw": plan.raw, "rewritten": plan.rewritten,
                        "keywords": plan.keywords, "expanded": plan.expanded}))

    print(S.section("8.2 并行检索 + RRF + 重排（retrieve）"))
    hits = retrieve(fx.index, fx.embedder, plan, config)
    print(S.kv("hit_count", len(hits)))
    print(S.kv("hits", S.hits_brief(hits)))

    print(S.section("8.3 拼 prompt（build_prompt）"))
    prompt = build_prompt(question, hits, config.max_prompt_chars)
    print(S.kv("prompt", prompt))
    print(S.kv("prompt_chars", len(prompt)))

    print(S.section("8.4 脚本模型流式分段产出（stream）"))
    model = S.make_scripted_model()
    evidence = [h.text for h in hits]
    segments = list(model.stream(prompt, evidence))
    print(S.kv("stream_segments", segments))
    print(S.kv("segment_count", len(segments)))

    print(S.section("8.5 经 RagService 主链路返回"))
    sess = rag.create_session(fx.tenant.id, fx.contributor.id, [fx.kb.id], "链路演示")
    result = rag.ask(fx.tenant.id, sess.id, question)
    print(S.kv("answer", result["answer"]))
    print(S.kv("citations", result["citations"]))
    print(S.kv("refused", result["refused"]))
    print(S.kv("query_plan", result["query_plan"]))
    print(S.kv("note", "mini 检索为 BM25 + 哈希向量 + RRF(k=60) + 词法重排；真实并行检索见 search_parallel.go#L108-L155"))


if __name__ == "__main__":
    main()
