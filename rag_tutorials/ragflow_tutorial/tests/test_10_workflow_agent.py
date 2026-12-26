# -*- coding: utf-8 -*-
"""workflow.py DSL 校验 / 执行轨迹 / 条件分支；agent.py 工具注册表与 Agentic RAG 循环。"""
import unittest

from mini_ragflow import (
    CanvasWorkflow,
    MemoryDB,
    MemoryDocEngine,
    NotFoundError,
    PermissionDeniedError,
    ScriptedModel,
    ToolRegistry,
    ValidationError,
    WorkflowError,
    validate,
)
from mini_ragflow.agent import AgenticRAG
from mini_ragflow.entities import Chunk


def _valid_spec() -> dict:
    return {
        "components": {
            "b": {"type": "begin"},
            "r": {"type": "retrieval", "config": {"query": "{{sys.query}}"}},
            "l": {"type": "llm", "config": {"prompt": "{{sys.query}}"}},
            "e": {"type": "end"},
        },
        "edges": [
            {"src": "b", "dst": "r"},
            {"src": "r", "dst": "l"},
            {"src": "l", "dst": "e"},
        ],
    }


class TestValidate(unittest.TestCase):
    def test_unknown_component(self):
        spec = {"components": {"x": {"type": "frob"}}, "edges": []}
        errors = validate(spec)
        self.assertTrue(any("unknown component: frob" in e for e in errors))

    def test_missing_start_node(self):
        spec = {"components": {"x": {"type": "llm"}}, "edges": []}
        self.assertIn("missing start node", validate(spec))

    def test_dangling_edge(self):
        spec = {
            "components": {"b": {"type": "begin"}},
            "edges": [{"src": "b", "dst": "zz"}],
        }
        self.assertIn("dangling edge: b->zz", validate(spec))

    def test_cycle_detected(self):
        spec = {
            "components": {"b": {"type": "begin"}, "x": {"type": "llm"}},
            "edges": [{"src": "b", "dst": "x"}, {"src": "x", "dst": "b"}],
        }
        self.assertIn("cycle detected", validate(spec))

    def test_undefined_variable(self):
        spec = {
            "components": {
                "b": {"type": "begin"},
                "l": {"type": "llm", "config": {"prompt": "{{nope.var}}"}},
            },
            "edges": [{"src": "b", "dst": "l"}],
        }
        self.assertIn("undefined variable: nope.var", validate(spec))

    def test_valid_spec_returns_empty(self):
        self.assertEqual(validate(_valid_spec()), [])


class TestCanvasWorkflowRun(unittest.TestCase):
    def setUp(self):
        self.wf = CanvasWorkflow(ScriptedModel(default="生成结果"))

    def test_trace_begin_to_end(self):
        run = self.wf.run(_valid_spec(), "查询问题")
        self.assertEqual(run.trace, ["b", "r", "l", "e"])
        self.assertIsNone(run.error)

    def test_outputs_present(self):
        run = self.wf.run(_valid_spec(), "查询问题")
        self.assertIn("b", run.outputs)
        self.assertIn("l", run.outputs)
        self.assertEqual(run.outputs["l"]["output"], "生成结果")

    def test_undefined_variable_run_error(self):
        spec = _valid_spec()
        spec["components"]["l"]["config"]["prompt"] = "{{nope.var}}"
        run = self.wf.run(spec, "q")
        self.assertIsNotNone(run.error)
        self.assertIn("undefined variable", run.error)

    def test_resolve_raises_workflow_error(self):
        with self.assertRaises(WorkflowError) as ctx:
            self.wf._resolve("zzz", "q", {})
        self.assertIn("undefined variable: zzz", str(ctx.exception))

    def test_condition_true_branch(self):
        comp = {
            "type": "condition",
            "config": {"expr": "var.score >= 0.5", "true": "e1", "false": "e2"},
        }
        outputs = {"variables": {"score": 0.9}}
        nxt = self.wf._next_node([], "c", comp, outputs)
        self.assertEqual(nxt, "e1")

    def test_condition_false_branch(self):
        comp = {
            "type": "condition",
            "config": {"expr": "var.score >= 0.5", "true": "e1", "false": "e2"},
        }
        outputs = {"variables": {"score": 0.1}}
        nxt = self.wf._next_node([], "c", comp, outputs)
        self.assertEqual(nxt, "e2")


class TestToolRegistry(unittest.TestCase):
    def setUp(self):
        self.reg = ToolRegistry()
        self.reg.register(
            "add", lambda args: args["a"] + args["b"],
            description="求和", scopes=("read",), required=("a", "b"),
        )

    def test_names_sorted(self):
        self.reg.register("zebra", lambda args: 1)
        self.assertEqual(self.reg.names(), ["add", "zebra"])

    def test_call_returns_result(self):
        result = self.reg.call("add", {"a": 1, "b": 2}, scopes=("read",))
        self.assertEqual(result, 3)

    def test_unknown_tool_not_found(self):
        with self.assertRaises(NotFoundError) as ctx:
            self.reg.call("nope", {})
        self.assertIn("unknown tool: nope", str(ctx.exception))

    def test_scope_insufficient(self):
        with self.assertRaises(PermissionDeniedError) as ctx:
            self.reg.call("add", {"a": 1, "b": 2}, scopes=("search",))
        self.assertIn("tool add requires scope read", str(ctx.exception))

    def test_missing_arg(self):
        with self.assertRaises(ValidationError) as ctx:
            self.reg.call("add", {"a": 1}, scopes=("read",))
        self.assertIn("tool add missing arg: b", str(ctx.exception))


def _agent_fixture(max_iterations: int = 4):
    db = MemoryDB()
    tenant = db.create_tenant("t1")
    kb = db.create_knowledgebase(tenant.id, "kb1")
    doc = db.add_document(kb.id, tenant.id, "d1.pdf", "线束")
    chunk = Chunk(
        id="chunk-0001", doc_id=doc.id, kb_id=kb.id, content="线束报价",
        doc_name="d1.pdf", page_num=1, tokens=5,
        metadata={"doc_id": doc.id, "page_num": 1, "tokens": 5},
    )
    db.add_chunks(kb.id, doc.id, [chunk])
    engine = MemoryDocEngine()
    engine.index_chunks([chunk])
    agent = AgenticRAG(
        db, engine, ScriptedModel(default="答案"), [kb.id],
        max_iterations=max_iterations,
    )
    return agent


class TestAgenticRAG(unittest.TestCase):
    def test_normal_plan_steps_structure(self):
        agent = _agent_fixture()
        result = agent.run("线束", plan=[
            {"tool": "search_chunks", "args": {"query": "线束"}, "stop": False},
            {"tool": "think", "args": {"thought": "汇总"}, "stop": True},
        ])
        self.assertEqual(len(result.steps), 2)
        for step in result.steps:
            self.assertEqual(
                set(step.keys()), {"step", "tool", "args", "result_size"}
            )

    def test_iterations_matches_steps(self):
        agent = _agent_fixture()
        result = agent.run("线束", plan=[
            {"tool": "think", "args": {"thought": "a"}, "stop": True},
        ])
        self.assertEqual(result.iterations, len(result.steps))

    def test_used_tools_sorted_set(self):
        agent = _agent_fixture()
        result = agent.run("线束", plan=[
            {"tool": "search_chunks", "args": {"query": "线束"}, "stop": False},
            {"tool": "think", "args": {"thought": "汇总"}, "stop": True},
        ])
        self.assertEqual(result.used_tools, sorted(set(result.used_tools)))
        self.assertIn("search_chunks", result.used_tools)

    def test_evidence_length_matches_steps(self):
        agent = _agent_fixture()
        result = agent.run("线束", plan=[
            {"tool": "search_chunks", "args": {"query": "线束"}, "stop": False},
            {"tool": "think", "args": {"thought": "汇总"}, "stop": True},
        ])
        self.assertEqual(len(result.evidence), len(result.steps))

    def test_citations_contain_chunk_id(self):
        agent = _agent_fixture()
        result = agent.run("线束", plan=[
            {"tool": "search_chunks", "args": {"query": "线束"}, "stop": True},
        ])
        self.assertEqual([c["chunk_id"] for c in result.citations], ["chunk-0001"])

    def test_max_iterations_truncation(self):
        agent = _agent_fixture(max_iterations=1)
        result = agent.run("线束", plan=[
            {"tool": "think", "args": {"thought": "a"}},
            {"tool": "think", "args": {"thought": "b"}},
        ])
        last = result.steps[-1]
        self.assertEqual(last["tool"], "stop")
        self.assertEqual(last["reason"], "max_iterations")


if __name__ == "__main__":
    unittest.main()
