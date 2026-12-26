# -*- coding: utf-8 -*-
"""第 26 章 检索与 Wiki 质量指标 —— recall@k、MRR、引用准确率、忠实度代理、
Wiki 覆盖率与事实准确率，口径与边界。

真实锚点：
- 评测类型与指标定义：``internal/types/evaluation.go``；
- 检索离线评估对应真实 RAG 链路；Wiki 质量对应知识页生成与维护服务；
- 真实侧 BLEU/ROUGE 使用第三方 NLP 库；mini 为简化 n-gram/LCS 实现。
mini 模块：mini_weknora/evalmetrics.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    RetrievalConfig,
    WikiBuilder,
    mrr,
    recall_at_k,
    citation_accuracy,
    faithfulness_proxy,
    understand_query,
    retrieve,
    wiki_coverage,
    wiki_accuracy,
)


def main() -> None:
    fx = S.build_fixture()
    config = RetrievalConfig(top_k=5)

    print(S.section("26.1 检索指标：recall@k 与 MRR"))
    cases = [
        {"question": "审批权限如何划分", "needle": "审批"},
        {"question": "报销时限是多久", "needle": "报销"},
    ]
    for case in cases:
        plan = understand_query(case["question"], [])
        hits = retrieve(fx.index, fx.embedder, plan, config)
        retrieved = [h.chunk_id for h in hits]
        relevant = {h.id for h in fx.chunks if case["needle"] in h.content}
        print(S.kv("case", {
            "question": case["question"],
            "relevant": sorted(relevant),
            "retrieved": retrieved,
            "recall@3": round(recall_at_k(relevant, retrieved, 3), 4),
            "mrr": round(mrr(relevant, retrieved), 4),
        }))

    print(S.section("26.2 引用准确率与忠实度代理"))
    plan = understand_query("审批权限如何划分", [])
    hits = retrieve(fx.index, fx.embedder, plan, config)
    gold = {h.id for h in fx.chunks if "审批" in h.content}
    predicted = [{"chunk_id": h.chunk_id} for h in hits]
    print(S.kv("citation_accuracy", round(citation_accuracy(predicted, gold), 4)))
    evidence = [h.text for h in hits]
    print(S.kv("faithfulness_proxy", round(faithfulness_proxy("审批权限按职级划分", evidence), 4)))

    print(S.section("26.3 Wiki 覆盖率与事实准确率"))
    wiki = WikiBuilder(fx.store).build_wiki(fx.tenant.id, fx.kb.id)
    concepts = ["审批", "报销", "供应商"]
    pages = wiki["pages"]
    print(S.kv("wiki_coverage", round(wiki_coverage(concepts, pages), 4)))
    source_text = " ".join(c.content for c in fx.chunks)
    facts = ["审批权限", "报销时限", "供应商准入"]
    print(S.kv("wiki_accuracy", round(wiki_accuracy(facts, source_text), 4)))

    print(S.section("26.4 指标口径边界"))
    print(S.kv("note", "忠实度代理是词项覆盖，非 NLI 判断；BLEU/ROUGE 为简化实现，不能替代真实离线评测"))


if __name__ == "__main__":
    main()
