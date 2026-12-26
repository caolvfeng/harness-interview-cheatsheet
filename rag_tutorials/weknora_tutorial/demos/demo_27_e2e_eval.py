# -*- coding: utf-8 -*-
"""第 27 章 端到端评测 —— RAG 问答批次、Agent 工具成功率、人工抽检表三段式评测。

真实锚点：
- 评测类型与指标：``internal/types/evaluation.go``；
- 端到端抽检与报告由真实服务侧生成；mini 用确定性脚本复现批次形态。
mini 模块：mini_weknora/{evalmetrics,retrieval,agent,dialog}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    RetrievalConfig,
    ReActAgent,
    Tool,
    ToolRegistry,
    recall_at_k,
    refusal_accuracy,
    agent_tool_success,
    understand_query,
    retrieve,
)


def main() -> None:
    fx = S.build_fixture()
    config = RetrievalConfig(top_k=5)

    print(S.section("27.1 RAG 批次评测（检索命中 + 拒答判定）"))
    rag_cases = [
        {"question": "审批权限如何划分", "needle": "审批", "gold_refusal": False, "pred_refusal": False},
        {"question": "和本制度无关的外星法律", "needle": "外星", "gold_refusal": True, "pred_refusal": True},
    ]
    rag_rows = []
    for case in rag_cases:
        plan = understand_query(case["question"], [])
        hits = retrieve(fx.index, fx.embedder, plan, config)
        relevant = {h.id for h in fx.chunks if case["needle"] in h.content}
        rag_rows.append({
            "question": case["question"],
            "recall@3": round(recall_at_k(relevant, [h.chunk_id for h in hits], 3), 4),
            "pred_refusal": case["pred_refusal"],
            "gold_refusal": case["gold_refusal"],
        })
        print(S.kv("row", rag_rows[-1]))
    print(S.kv("refusal_accuracy", round(refusal_accuracy(
        [r["pred_refusal"] for r in rag_rows], [r["gold_refusal"] for r in rag_rows]), 4)))

    print(S.section("27.2 Agent 工具成功率"))
    def kb_search(query: str) -> str:
        hits = retrieve(fx.index, fx.embedder, understand_query(query, []), config)
        return "；".join(h.text.splitlines()[0] for h in hits)

    registry = ToolRegistry()
    registry.register(Tool("kb_search", "检索知识库",
                           {"properties": {"query": {"type": "string"}}, "required": ["query"]}, kb_search))
    agent = ReActAgent(registry, max_steps=4)
    runs = [agent.run("在知识库查询审批权限"), agent.run("在知识库查询报销时限")]
    tool_ok = [bool(run.used_tools) for run in runs]
    print(S.kv("agent_status", [{"status": r.status, "tools": r.used_tools} for r in runs]))
    print(S.kv("tool_success", round(agent_tool_success(tool_ok), 4)))

    print(S.section("27.3 人工抽检表（人工判定列留待标注，占位口径）"))
    spot_check = [
        {"question": "审批权限如何划分", "answer": "按职级与金额分级审批", "citations": 1,
         "faithfulness": "待人工核", "human_verdict": "待标注"},
        {"question": "报销时限是多久", "answer": "费用发生后规定时限内提交", "citations": 1,
         "faithfulness": "待人工核", "human_verdict": "待标注"},
    ]
    for row in spot_check:
        print(S.kv("spot", row))


if __name__ == "__main__":
    main()
