# -*- coding: utf-8 -*-
"""agent.py 工具注册、ReAct 编排、审批闸门、沙箱、MCP、技能、长期记忆。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import agent  # noqa: E402
from mini_weknora.errors import NotFoundError, ValidationError  # noqa: E402


class TestToolDefaults(unittest.TestCase):
    def test_all_defaults(self) -> None:
        t = agent.Tool(name="x", description="d")
        self.assertEqual((t.parameters_schema, t.handler, t.requires_approval), ({}, None, False))
        self.assertEqual(agent.ToolCall(action="a").args, {})
        step = agent.AgentStep(thought="t")
        self.assertEqual((step.action, step.args, step.observation), (None, {}, ""))
        run = agent.AgentRun()
        self.assertEqual((run.answer, run.steps, run.used_tools, run.status, run.pending_tool),
                         ("", [], [], "completed", None))


class TestToolRegistry(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = agent.ToolRegistry()
        self.tool = agent.Tool(
            name="echo", description="回声",
            parameters_schema={"required": ["q"], "properties": {"q": {"type": "string"}}},
            handler=lambda **kw: f"got {kw}",
        )
        self.reg.register(self.tool)

    def test_specs_duplicate_unknown(self) -> None:
        self.assertEqual(self.reg.list_specs()[0]["name"], "echo")
        with self.assertRaises(ValidationError) as ctx:
            self.reg.register(self.tool)
        self.assertIn("already registered", str(ctx.exception))
        with self.assertRaises(NotFoundError) as ctx:
            self.reg.get("nope")
        self.assertIn("tool nope not found", str(ctx.exception))

    def test_call_and_missing_argument(self) -> None:
        self.assertEqual(self.reg.call("echo", {"q": "hi"}), "got {'q': 'hi'}")
        with self.assertRaises(ValidationError) as ctx:
            self.reg.call("echo", {})
        self.assertIn("missing required argument: q", str(ctx.exception))

    def test_type_mismatch(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.reg.call("echo", {"q": 123})
        self.assertIn("must be string", str(ctx.exception))
        num = agent.Tool(name="num", description="n",
                         parameters_schema={"properties": {"x": {"type": "number"}}},
                         handler=lambda **kw: 1)
        self.reg.register(num)
        with self.assertRaises(ValidationError) as ctx:
            self.reg.call("num", {"x": "five"})
        self.assertIn("must be number", str(ctx.exception))

    def test_no_handler(self) -> None:
        self.reg.register(agent.Tool(name="plain", description="p"))
        with self.assertRaises(ValidationError) as ctx:
            self.reg.call("plain", {})
        self.assertIn("has no handler", str(ctx.exception))


class TestScriptedBrain(unittest.TestCase):
    def setUp(self) -> None:
        self.brain = agent.ScriptedBrain()

    def test_keyword_actions(self) -> None:
        self.assertEqual(self.brain.decide("查一下知识库", [])["action"].action, "kb_search")
        self.assertEqual(self.brain.decide("帮我联网搜索", [])["action"].action, "web_search")
        self.assertEqual(self.brain.decide("执行命令", [])["action"].action, "run_command")

    def test_fallback_and_observation_close(self) -> None:
        self.assertIn("final", self.brain.decide("今天天气", []))
        self.assertIn("final", self.brain.decide("任意问题", ["上一轮观察"]))

    def test_default_no_arg_legacy_two_step(self) -> None:
        # 无参构造与旧版一致：首轮走关键词动作，拿到观察后即收口。
        brain = agent.ScriptedBrain()
        first = brain.decide("查一下知识库", [])
        self.assertNotIn("final", first)
        self.assertEqual(first["action"].action, "kb_search")
        second = brain.decide("查一下知识库", ["证据文档A"])
        self.assertIn("final", second)

    def test_plan_consumed_two_steps_then_close(self) -> None:
        brain = agent.ScriptedBrain(plan=["kb_search", "web_search"])
        r1 = brain.decide("问题", [])
        r2 = brain.decide("问题", ["证据A"])
        r3 = brain.decide("问题", ["证据B"])
        self.assertEqual(r1["action"].action, "kb_search")
        self.assertEqual(r2["action"].action, "web_search")
        self.assertIn("final", r3)

    def test_repeat_last_triggers_no_new_evidence(self) -> None:
        brain = agent.ScriptedBrain(plan=["kb_search"], repeat_last=1)
        self.assertEqual(brain.decide("问题", [])["action"].action, "kb_search")
        self.assertEqual(brain.decide("问题", ["证据A"])["action"].action, "kb_search")

    def test_reject_tool_first_round(self) -> None:
        brain = agent.ScriptedBrain(reject_tool="ghost")
        decision = brain.decide("查一下知识库", [])
        self.assertEqual(decision["action"].action, "ghost")


class TestApprovalGate(unittest.TestCase):
    def test_pending_approve_reject(self) -> None:
        gate = agent.ApprovalGate()
        aid = gate.request("run_command", {"cmd": "ls"})
        self.assertEqual(gate.state(aid), "pending")
        gate.approve(aid)
        self.assertEqual(gate.state(aid), "approved")
        gate.reject(aid)
        self.assertEqual(gate.state(aid), "rejected")

    def test_unknown_and_missing_approve(self) -> None:
        self.assertEqual(agent.ApprovalGate().state("approval-99"), "unknown")
        with self.assertRaises(NotFoundError) as ctx:
            agent.ApprovalGate().approve("approval-99")
        self.assertIn("approval approval-99 not found", str(ctx.exception))


class _LoopBrain:
    """永不收口的确定性决策器，用于压步数上限。"""

    def decide(self, question: str, observations: list) -> dict:
        return {"thought": "继续循环", "action": agent.ToolCall("kb_search", {"query": question})}


class TestReActAgent(unittest.TestCase):
    def _registry(self, tool_name: str, handler, requires_approval: bool = False) -> agent.ToolRegistry:
        reg = agent.ToolRegistry()
        reg.register(agent.Tool(name=tool_name, description="d", handler=handler,
                                requires_approval=requires_approval))
        return reg

    def test_completed_flow(self) -> None:
        reg = self._registry("kb_search", lambda **kw: "证据文档A")
        run = agent.ReActAgent(reg, brain=agent.ScriptedBrain()).run("查一下知识库")
        self.assertEqual(run.used_tools, ["kb_search"])
        self.assertTrue(run.answer)
        self.assertEqual((run.status, len(run.steps)), ("completed", 2))

    def test_pending_approval(self) -> None:
        reg = self._registry("run_command", lambda **kw: "ok", requires_approval=True)
        run = agent.ReActAgent(reg, brain=agent.ScriptedBrain()).run("执行命令")
        self.assertEqual((run.status, run.pending_tool), ("pending_approval", "run_command"))

    def test_max_steps(self) -> None:
        reg = self._registry("kb_search", lambda **kw: "ok")
        run = agent.ReActAgent(reg, brain=_LoopBrain(), max_steps=2,
                               stop_on_no_new_evidence=False).run("问题")
        self.assertEqual((run.status, len(run.steps)), ("max_steps", 2))

    def test_failure_recorded(self) -> None:
        def boom(**kw):
            raise RuntimeError("down")
        reg2 = self._registry("kb_search", boom)
        run2 = agent.ReActAgent(reg2, brain=agent.ScriptedBrain()).run("查知识库")
        self.assertTrue(any(s.observation.startswith("tool failed") for s in run2.steps))

    def _two_tool_registry(self) -> agent.ToolRegistry:
        reg = agent.ToolRegistry()
        reg.register(agent.Tool(name="kb_search", description="d", handler=lambda **kw: "证据A"))
        reg.register(agent.Tool(name="web_search", description="d", handler=lambda **kw: "证据B"))
        return reg

    def test_plan_two_step_run_completes(self) -> None:
        run = agent.ReActAgent(self._two_tool_registry(),
                               brain=agent.ScriptedBrain(plan=["kb_search", "web_search"])).run("问题")
        self.assertEqual(run.status, "completed")
        self.assertEqual(run.used_tools, ["kb_search", "web_search"])
        self.assertEqual(len(run.steps), 3)

    def test_repeat_last_run_no_new_evidence(self) -> None:
        run = agent.ReActAgent(self._two_tool_registry(),
                               brain=agent.ScriptedBrain(plan=["kb_search"], repeat_last=1)).run("问题")
        self.assertEqual(run.status, "no_new_evidence")
        self.assertEqual(run.used_tools, ["kb_search"])

    def test_plan_max_steps_one(self) -> None:
        run = agent.ReActAgent(self._two_tool_registry(),
                               brain=agent.ScriptedBrain(plan=["kb_search", "web_search"]),
                               max_steps=1).run("问题")
        self.assertEqual((run.status, len(run.steps)), ("max_steps", 1))

    def test_reject_tool_failure_then_close(self) -> None:
        run = agent.ReActAgent(self._two_tool_registry(),
                               brain=agent.ScriptedBrain(reject_tool="ghost")).run("查一下知识库")
        self.assertEqual(run.status, "completed")
        self.assertTrue(run.steps[0].observation.startswith("tool failed"))
        self.assertIn("ghost", run.used_tools)

    def test_run_status_literals(self) -> None:
        # 五态：completed / max_steps / no_new_evidence / pending_approval / failed；默认 completed。
        self.assertEqual(agent.AgentRun().status, "completed")
        self.assertIn(agent.AgentRun().status,
                      {"completed", "max_steps", "no_new_evidence", "pending_approval", "failed"})


class TestSandbox(unittest.TestCase):
    def test_backends_and_local_stub(self) -> None:
        self.assertEqual(agent.SANDBOX_BACKENDS, ("local", "docker", "e2b", "cube"))
        for backend in agent.SANDBOX_BACKENDS:
            self.assertIsInstance(agent.Sandbox(backend=backend).run("echo hi"), str)
        self.assertEqual(agent.Sandbox().run("echo hello world"), "hello world")
        self.assertEqual(agent.Sandbox().run("ls"), ".")
        self.assertIn("cat output", agent.Sandbox().run("cat a.txt"))

    def test_unknown_backend_and_network(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            agent.Sandbox(backend="k8s")
        self.assertIn("unknown sandbox backend", str(ctx.exception))
        with self.assertRaises(ValidationError) as ctx:
            agent.Sandbox(network="open")
        self.assertIn("network=deny", str(ctx.exception))

    def test_allowlist_and_remote_placeholder(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            agent.Sandbox().run("rm -rf /")
        self.assertIn("not in sandbox allowlist", str(ctx.exception))
        self.assertIn("docker sandbox", agent.Sandbox(backend="docker").run("echo hi"))


class TestMcp(unittest.TestCase):
    def setUp(self) -> None:
        self.server = agent.MCPServer("srv")
        self.server.register_tool(agent.Tool(name="t1", description="d", handler=lambda **kw: 42))
        self.client = agent.MCPClient(self.server)

    def test_list_and_call(self) -> None:
        self.assertEqual(self.client.list_tools(), [{"name": "t1", "description": "d"}])
        self.assertEqual(self.client.call("t1", {"a": 1}), 42)

    def test_unknown_tool(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.client.call("nope", {})
        self.assertIn("mcp tool nope not found", str(ctx.exception))


class TestSkillCatalog(unittest.TestCase):
    def test_three_sources_and_records(self) -> None:
        cat = agent.SkillCatalog()
        for source in agent.SKILL_SOURCES:
            self.assertEqual(cat.install(source, f"skill-{source}"), f"skill-{source}")
        self.assertEqual(len(cat.list()), 3)
        cat2 = agent.SkillCatalog()
        cat2.install("git", "skill-a")
        self.assertEqual(cat2.list(), [{"name": "skill-a", "source": "git"}])

    def test_bad_source(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            agent.SkillCatalog().install("tarball", "x")
        self.assertIn("unsupported skill source", str(ctx.exception))


class TestMemory(unittest.TestCase):
    def test_store_all_and_propose_pending(self) -> None:
        store = agent.MemoryStore()
        m1 = store.add("t1", "s", "c")
        m2 = store.add("t1", "s2", "c2")
        self.assertEqual((len(store.all()), m1["id"], store.by_status("pending")), (2, "mem-1", [m1, m2]))
        self.assertEqual(agent.MemoryService().propose("t1", "偏好", "简洁回答")["status"], "pending")

    def test_approved_recalled(self) -> None:
        svc = agent.MemoryService()
        m = svc.propose("t1", "偏好", "用户喜欢简洁回答")
        svc.approve(m["id"])
        self.assertEqual([x["id"] for x in svc.recall("t1", "简洁")], [m["id"]])

    def test_rejected_pending_isolation_unknown(self) -> None:
        svc = agent.MemoryService()
        m = svc.propose("t1", "偏好", "内容")
        svc.reject(m["id"])
        self.assertEqual(svc.recall("t1", "偏好"), [])
        svc.propose("t1", "偏好", "未审批内容")
        self.assertEqual(svc.recall("t1", "偏好"), [])
        approved = svc.propose("t1", "偏好", "a")
        svc.approve(approved["id"])
        self.assertEqual(svc.recall("t2", "偏好"), [])
        with self.assertRaises(NotFoundError) as ctx:
            agent.MemoryService().approve("mem-99")
        self.assertIn("memory mem-99 not found", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
