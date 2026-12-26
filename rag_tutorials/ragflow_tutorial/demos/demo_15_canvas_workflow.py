# -*- coding: utf-8 -*-
"""第 15 章 Canvas 工作流：演示 DSL 校验（合法链 begin→retrieval→llm→condition→end）
与五类错误文案（unknown component / missing start node / dangling edge / cycle detected /
undefined variable），并运行 CanvasWorkflow.run 查看 outputs / trace / error，
condition 组件按数值阈值分别走 true 与 false 两条分支。

真实锚点：internal/agent/canvas/canvas.go（commit 229eb4dc）；组件调度见
internal/agent/component/agent.go，变量引用与条件分支在 Canvas DSL 编译期解析。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import CanvasWorkflow, DialogService, ScriptedModel, validate


def _legal_spec(expr: str, true_end: str, false_end: str) -> dict:
    """组装 begin→retrieval→llm→condition→end 的合法 DSL。"""
    return {
        "components": {
            "begin": {"type": "begin", "config": {}},
            "retrieval": {"type": "retrieval", "config": {"query": "{{sys.query}}"}},
            "llm": {"type": "llm", "config": {"prompt": "{{sys.query}} 依据：{{retrieval.chunks}}"}},
            "condition": {"type": "condition", "config": {"expr": expr, "true": true_end, "false": false_end}},
            true_end: {"type": "end", "config": {}},
            false_end: {"type": "end", "config": {}},
        },
        "edges": [
            {"src": "begin", "dst": "retrieval"},
            {"src": "retrieval", "dst": "llm"},
            {"src": "llm", "dst": "condition"},
            {"src": "condition", "dst": true_end},
            {"src": "condition", "dst": false_end},
        ],
    }


def _invalid_specs() -> list[tuple[str, dict]]:
    """五类非法 DSL：返回 (场景名, spec)。"""
    unknown = {
        "components": {"begin": {"type": "begin", "config": {}}, "bad": {"type": "summarizer", "config": {}}},
        "edges": [{"src": "begin", "dst": "bad"}],
    }
    no_start = {"components": {"x": {"type": "llm", "config": {"prompt": "{{sys.query}}"}}}, "edges": []}
    dangling = {
        "components": {"begin": {"type": "begin", "config": {}}, "llm": {"type": "llm", "config": {}}},
        "edges": [{"src": "begin", "dst": "llm"}, {"src": "llm", "dst": "ghost"}],
    }
    cycle = {
        "components": {
            "begin": {"type": "begin", "config": {}},
            "c1": {"type": "llm", "config": {}},
            "c2": {"type": "llm", "config": {}},
        },
        "edges": [{"src": "begin", "dst": "c1"}, {"src": "c1", "dst": "c2"}, {"src": "c2", "dst": "c1"}],
    }
    undefined = {
        "components": {
            "begin": {"type": "begin", "config": {}},
            "llm": {"type": "llm", "config": {"prompt": "{{unknown.thing}}"}},
            "end": {"type": "end", "config": {}},
        },
        "edges": [{"src": "begin", "dst": "llm"}, {"src": "llm", "dst": "end"}],
    }
    return [("unknown component", unknown), ("missing start node", no_start),
            ("dangling edge", dangling), ("cycle detected", cycle), ("undefined variable", undefined)]


def main() -> None:
    fx = S.build_fixture()
    model = ScriptedModel(rules=[("线束", "依据召回分块作答 [ID:0]")], default="按知识库依据回答。")
    dialog = DialogService(fx.db, fx.engine, model, kb_ids=[fx.kb.id])
    wf = CanvasWorkflow(model, dialog=dialog)

    print(S.section("合法 DSL 校验"))
    spec_ok = _legal_spec("var.score >= 0.2", "end_pass", "end_review")
    print(S.kv("validate_errors", validate(spec_ok)))

    print(S.section("五类非法 DSL 校验与运行错误"))
    for name, spec in _invalid_specs():
        errors = validate(spec)
        run = wf.run(spec, "线束报价")
        print(S.kv(name, {"validate_errors": errors, "run_error": run.error}))

    print(S.section("条件分支：高阈值走 false 分支（end_review）"))
    run_high = wf.run(_legal_spec("var.score >= 0.2", "end_pass", "end_review"), "线束报价与铜价联动")
    print(S.kv("trace", run_high.trace))
    print(S.kv("output_keys", sorted(run_high.outputs)))
    print(S.kv("error", run_high.error))

    print(S.section("条件分支：低阈值走 true 分支（end_pass）"))
    run_low = wf.run(_legal_spec("var.score < 1.0", "end_pass", "end_review"), "线束报价与铜价联动")
    print(S.kv("trace", run_low.trace))
    print(S.kv("output_keys", sorted(run_low.outputs)))
    print(S.kv("error", run_low.error))

    print(S.section("运行结果摘录"))
    print(S.kv("retrieval_chunks", run_high.outputs.get("retrieval", {}).get("chunks", [])))
    print(S.kv("llm_output", run_high.outputs.get("llm", {}).get("output", "")))


if __name__ == "__main__":
    main()
