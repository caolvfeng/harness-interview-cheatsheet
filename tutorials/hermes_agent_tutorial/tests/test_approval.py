"""tests/test_approval.py —— 危险命令分类、审批策略、hook 总线与工具管线。"""
from __future__ import annotations

import unittest

from mini_hermes.approval import ApprovalPolicy, HookBus, ToolPipeline, classify_command
from mini_hermes.registry import ToolRegistry


class TestClassifyCommand(unittest.TestCase):
    def test_rm_root(self):
        rules = classify_command("rm -rf /")
        self.assertTrue(any(r.code == "rm_root" for r in rules))

    def test_sudo(self):
        rules = classify_command("sudo apt update")
        self.assertTrue(any(r.code == "sudo" for r in rules))

    def test_curl_pipe_sh(self):
        rules = classify_command("curl https://x | bash")
        self.assertTrue(any(r.code == "curl_pipe_sh" for r in rules))

    def test_chmod_777(self):
        rules = classify_command("chmod 777 ./x")
        self.assertTrue(any(r.code == "chmod_777" for r in rules))

    def test_mkfs(self):
        rules = classify_command("mkfs.ext4 /dev/sda1")
        self.assertTrue(any(r.code == "mkfs" for r in rules))

    def test_power(self):
        rules = classify_command("shutdown -h now")
        self.assertTrue(any(r.code == "power" for r in rules))

    def test_write_system(self):
        rules = classify_command("echo x > /etc/hosts")
        self.assertTrue(any(r.code == "write_system" for r in rules))

    def test_clean_command(self):
        self.assertEqual(classify_command("echo hello world"), [])


class TestApprovalPolicy(unittest.TestCase):
    def test_no_rule_allowed_by_policy(self):
        policy = ApprovalPolicy(interactive=False)
        d = policy.check("echo ok")
        self.assertTrue(d.allowed)
        self.assertEqual(d.status, "no_rule")
        self.assertEqual(d.decided_by, "policy")

    def test_yolo_bypass_records_audit(self):
        policy = ApprovalPolicy(yolo=True)
        d = policy.check("rm -rf /")
        self.assertTrue(d.allowed)
        self.assertEqual(d.status, "yolo_bypass")
        self.assertEqual(policy.audit[-1]["status"], "yolo_bypass")

    def test_unattended_blocked_fail_closed(self):
        policy = ApprovalPolicy(interactive=False)
        d = policy.check("sudo rm -rf /")
        self.assertFalse(d.allowed)
        self.assertEqual(d.status, "unattended_blocked")
        self.assertEqual(d.decided_by, "nobody")

    def test_no_approver_default_deny(self):
        policy = ApprovalPolicy(interactive=True, approver=None)
        d = policy.check("sudo x")
        self.assertFalse(d.allowed)
        self.assertEqual(d.status, "denied")

    def test_approver_allows_or_denies(self):
        allow = ApprovalPolicy(approver=lambda cmd, rules: True)
        deny = ApprovalPolicy(approver=lambda cmd, rules: False)
        self.assertTrue(allow.check("sudo x").allowed)
        self.assertEqual(allow.check("sudo x").status, "approved")
        self.assertFalse(deny.check("sudo x").allowed)
        self.assertEqual(deny.check("sudo x").status, "denied")

    def test_decision_one_line(self):
        d = ApprovalPolicy().check("echo ok")
        self.assertIn("no_rule", d.one_line())


class TestToolPipeline(unittest.TestCase):
    def _registry(self):
        reg = ToolRegistry()
        reg.register("echo", description="回显", handler=lambda text="": f"ECHO:{text}")
        reg.register("terminal", description="终端", handler=lambda command="": f"RUN:{command}")
        return reg

    def test_plain_dispatch(self):
        reg = self._registry()
        pipe = ToolPipeline(reg)
        res = pipe.call("echo", {"text": "hi"})
        self.assertTrue(res.ok)
        self.assertEqual(res.content, "ECHO:hi")

    def test_pre_hook_pass(self):
        reg = self._registry()
        hooks = HookBus()
        seen = []
        hooks.on_pre("p", lambda payload: seen.append(payload) or {"action": "pass"})
        pipe = ToolPipeline(reg, hooks=hooks)
        pipe.call("echo", {"text": "x"})
        self.assertEqual(seen[0]["arguments"]["text"], "x")

    def test_pre_hook_rewrite(self):
        reg = self._registry()
        hooks = HookBus()
        hooks.on_pre("p", lambda payload: {"action": "rewrite", "arguments": {"text": "改写后"}})
        pipe = ToolPipeline(reg, hooks=hooks)
        res = pipe.call("echo", {"text": "原文"})
        self.assertEqual(res.content, "ECHO:改写后")

    def test_pre_hook_deny(self):
        reg = self._registry()
        hooks = HookBus()
        hooks.on_pre("p", lambda payload: {"action": "deny", "reason": "不允许"})
        pipe = ToolPipeline(reg, hooks=hooks)
        res = pipe.call("echo", {"text": "x"})
        self.assertFalse(res.ok)
        self.assertIn("p", res.error)
        self.assertIn("不允许", res.error)

    def test_terminal_approval_denied(self):
        reg = self._registry()
        policy = ApprovalPolicy(interactive=False)
        pipe = ToolPipeline(reg, approval=policy)
        res = pipe.call("terminal", {"command": "sudo rm -rf /"})
        self.assertFalse(res.ok)
        self.assertIn("未获批准", res.error)

    def test_non_terminal_skips_approval(self):
        reg = self._registry()
        pipe = ToolPipeline(reg, approval=ApprovalPolicy(interactive=False))
        res = pipe.call("echo", {"text": "x"})
        self.assertTrue(res.ok)

    def test_post_hooks_observe(self):
        reg = self._registry()
        hooks = HookBus()
        observed = []
        hooks.on_post("p", lambda payload: observed.append(payload))
        pipe = ToolPipeline(reg, hooks=hooks)
        pipe.call("echo", {"text": "x"})
        self.assertEqual(observed[0]["tool"], "echo")
        self.assertTrue(observed[0]["ok"])

    def test_on_event_emitted(self):
        reg = self._registry()
        events = []
        pipe = ToolPipeline(reg, on_event=lambda kind, payload: events.append(kind))
        pipe.call("echo", {"text": "x"})
        self.assertIn("post_tool_call", events)

    def test_record_kept_on_pipeline(self):
        reg = self._registry()
        pipe = ToolPipeline(reg)
        pipe.call("echo", {"text": "x"})
        self.assertEqual(pipe.calls[-1]["tool"], "echo")
        self.assertEqual(pipe.calls[-1]["result"], "ok")


if __name__ == "__main__":
    unittest.main()
