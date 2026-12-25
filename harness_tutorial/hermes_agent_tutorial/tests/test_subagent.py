"""tests/test_subagent.py —— delegate_task 隔离、独立预算、顺序回填与委派深度守卫。"""
from __future__ import annotations

import unittest

from mini_hermes.loop import AIAgent
from mini_hermes.config import HermesConfig
from mini_hermes.provider import ScriptedModel
from mini_hermes.subagent import delegate_task, delegate_tasks
from tests._helpers import mk_home, cleanup_home, FakeAgent


def _parent(home, replies: list[str], *, depth: int = 0) -> AIAgent:
    model = ScriptedModel("t", [{"content": r} for r in replies])
    return AIAgent(model, home=home, config=HermesConfig(max_turns=5), depth=depth)


class TestDelegateTask(unittest.TestCase):
    def test_delegate_ok(self):
        home = mk_home()
        try:
            parent = _parent(home, ["父答", "子答"])
            parent.run_conversation("父任务")
            result = delegate_task(parent, "子任务", label="sub")
            self.assertEqual(result.status, "ok")
            self.assertEqual(result.output, "子答")
            self.assertEqual(result.inherited_messages, 0)
            self.assertFalse(result.session_id == parent.session_id)
        finally:
            cleanup_home(home)

    def test_delegate_error_captured(self):
        home = mk_home()
        try:
            parent = _parent(home, ["父答"])
            parent.run_conversation("父")
            # 替身：spawn 出的子代理 chat 直接抛错，被 delegate_task 捕获为 error
            parent.spawn_child = lambda task, **kw: FakeAgent(fail=RuntimeError("崩了"))
            result = delegate_task(parent, "会失败的子任务")
            self.assertEqual(result.status, "error")
            self.assertIn("RuntimeError", result.output)
        finally:
            cleanup_home(home)

    # 【原缺陷 D-02，已修复】parallel=True 的 delegate_tasks 曾让多个子代理线程
    # 并发写父代理同一条 sqlite 连接，触发 InterfaceError。现在 SessionStore 用
    # threading.RLock 把每次连接访问串行化（mini_hermes/session.py::_locked）。
    def test_delegate_tasks_preserves_order_parallel(self):
        home = mk_home()
        try:
            def echo(request):  # 每个子代理一份脚本，回复内容由任务文本决定（并发下也确定）
                return {"content": f"子:{request['messages'][-1]['content']}"}

            parent = AIAgent(
                ScriptedModel("t", [{"content": "父答"}]),
                home=home, config=HermesConfig(max_turns=5),
                child_model_factory=lambda: ScriptedModel("child", [echo]),
            )
            parent.run_conversation("父")
            results = delegate_tasks(parent, ["任务一", "任务二", "任务三"], parallel=True)
            # 三个子任务并发执行，但结果严格按原调用顺序回填
            self.assertEqual([r.output for r in results], ["子:任务一", "子:任务二", "子:任务三"])
            self.assertEqual([r.task for r in results], ["任务一", "任务二", "任务三"])
            self.assertEqual(len(results), 3)
            # 并发子代理各自会话隔离：三个 session_id 互不相同，也都不是父会话
            sessions = {r.session_id for r in results}
            self.assertEqual(len(sessions), 3)
            self.assertNotIn(parent.session_id, sessions)
        finally:
            cleanup_home(home)

    def test_delegate_tasks_sequential(self):
        home = mk_home()
        try:
            parent = _parent(home, ["父答", "甲", "乙"])
            parent.run_conversation("父")
            results = delegate_tasks(parent, ["甲", "乙"], parallel=False)
            self.assertEqual([r.output for r in results], ["甲", "乙"])
        finally:
            cleanup_home(home)

    def test_depth_guard_blocks_child_delegation(self):
        home = mk_home()
        try:
            child = _parent(home, ["子答"], depth=1)
            self.assertFalse(child.can_delegate)
            out = child._run_agent_loop_tool("delegate_task", {"task": "再委派"})
            self.assertIn("子代理不能再委派", out)
        finally:
            cleanup_home(home)

    def test_child_history_isolated_from_parent(self):
        home = mk_home()
        try:
            parent = _parent(home, ["父答", "子答"])
            parent.run_conversation("父任务")
            result = delegate_task(parent, "子任务")
            # 子代理只有自己的一轮（1 user + 1 assistant）
            self.assertEqual(result.child_history_len, 2)
        finally:
            cleanup_home(home)


if __name__ == "__main__":
    unittest.main()
