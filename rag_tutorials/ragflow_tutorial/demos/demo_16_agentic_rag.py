# -*- coding: utf-8 -*-
"""第 16 章 Agentic RAG：演示 AgenticRAG 的工具循环——按计划逐步调用
search_chunks → grep_chunks → think → todo_write，累积 evidence 与 citations，
记录 steps / iterations / used_tools；当计划步数超过 max_iterations 时，循环结束后
追加 stop 步骤（reason=max_iterations）。

真实锚点：internal/agentic_rag/agent.go（commit 229eb4dc，MaxIterations 上限见
agent.go:68-69、defaultMaxIterations 见 agent.go:165）；工具循环编排见 internal/agent。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import AgenticRAG, ScriptedModel


def _evidence_brief(result) -> dict:
    """证据摘要：只保留工具名与结果规模，避免快照携带全量分块文本。"""
    if isinstance(result, (list, dict)):
        return {"result_size": len(result)}
    return {"result_size": 1}


def _citation_brief(citations: list[dict]) -> list[dict]:
    return [{"chunk_id": c["chunk_id"], "doc_name": c.get("doc_name", "")} for c in citations]


def main() -> None:
    fx = S.build_fixture()
    model = ScriptedModel(rules=[("成本", "依据召回分块作答 [ID:0]")], default="结合已检索依据作答。")

    print(S.section("正常工具循环：search_chunks → grep_chunks → think → todo_write"))
    agent = AgenticRAG(fx.db, fx.engine, model, kb_ids=[fx.kb.id], max_iterations=4)
    plan = [
        {"tool": "search_chunks", "args": {"query": "铜价 线束 报价"}, "stop": False},
        {"tool": "grep_chunks", "args": {"pattern": "铝合金"}, "stop": False},
        {"tool": "think", "args": {"thought": "线束与材料两类依据已定位，可以汇总"}, "stop": False},
        {"tool": "todo_write", "args": {"todos": ["复核 BOM 增量假设"]}, "stop": True},
    ]
    res = agent.run("铜价上涨如何影响线束报价？", plan=plan)
    print(S.kv("answer", res.answer))
    print(S.kv("iterations", res.iterations))
    print(S.kv("used_tools", res.used_tools))
    print(S.kv("steps", res.steps))
    print(S.kv("citations", _citation_brief(res.citations)))
    print(S.kv("evidence", [dict({"tool": e["tool"]}, **_evidence_brief(e["result"])) for e in res.evidence]))

    print(S.section("迭代上限：plan 长于 max_iterations，记 stop=max_iterations"))
    agent_limited = AgenticRAG(fx.db, fx.engine, model, kb_ids=[fx.kb.id], max_iterations=2)
    long_plan = [
        {"tool": "search_chunks", "args": {"query": "材料成本预测"}, "stop": False},
        {"tool": "grep_chunks", "args": {"pattern": "碳酸锂"}, "stop": False},
        {"tool": "think", "args": {"thought": "继续核对依据"}, "stop": False},
        {"tool": "list_chunks", "args": {}, "stop": True},
    ]
    res2 = agent_limited.run("材料成本如何预测？", plan=long_plan)
    print(S.kv("steps", res2.steps))
    print(S.kv("iterations", res2.iterations))
    print(S.kv("used_tools", res2.used_tools))
    print(S.kv("answer", res2.answer))


if __name__ == "__main__":
    main()
