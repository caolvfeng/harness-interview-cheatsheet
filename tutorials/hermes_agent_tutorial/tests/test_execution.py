"""tests/test_execution.py —— 本地/假容器后端、输出截断与终端工具编排。"""
from __future__ import annotations

import unittest

from mini_hermes.execution import (
    BACKENDS, FakeContainerBackend, LocalBackend, TerminalTool,
)


class TestLocalBackend(unittest.TestCase):
    def test_echo(self):
        backend = LocalBackend()
        res = backend.run("echo hello")
        self.assertEqual(res.exit_code, 0)
        self.assertIn("hello", res.stdout)
        self.assertEqual(res.backend, "local")

    def test_env_passthrough_keys(self):
        backend = LocalBackend()
        res = backend.run("echo x", env={"MY_VAR": "1"})
        self.assertEqual(res.env_keys, ["MY_VAR"])

    def test_missing_command_exit_code(self):
        backend = LocalBackend()
        res = backend.run("definitely_not_a_real_command_xyz")
        self.assertNotEqual(res.exit_code, 0)


class TestFakeContainerBackend(unittest.TestCase):
    def setUp(self):
        self.b = FakeContainerBackend()

    def test_pwd(self):
        res = self.b.run("pwd")
        self.assertEqual(res.exit_code, 0)
        self.assertEqual(res.stdout.strip(), "/workspace")

    def test_echo(self):
        res = self.b.run("echo 你好")
        self.assertEqual(res.stdout.strip(), "你好")

    def test_echo_env_substitution(self):
        res = self.b.run("echo $HERMES_ENV", env={"HERMES_ENV": "prod", "SECRET": "z"})
        self.assertEqual(res.stdout.strip(), "prod")
        self.assertEqual(res.env_keys, ["HERMES_ENV"])
        self.assertEqual(self.b.invocations[-1]["dropped"], ["SECRET"])

    def test_ls(self):
        res = self.b.run("ls")
        self.assertIn("data", res.stdout)

    def test_cat_os_release(self):
        res = self.b.run("cat /etc/os-release")
        self.assertIn("Hermes", res.stdout)

    def test_unknown_command(self):
        res = self.b.run("rmtree")
        self.assertEqual(res.exit_code, 127)
        self.assertIn("not found", res.stderr)

    def test_empty_command(self):
        res = self.b.run("")
        self.assertEqual(res.exit_code, 2)

    def test_backend_isolation(self):
        self.assertTrue(self.b.isolated)
        self.assertEqual(self.b.name, "docker")


class TestTerminalTool(unittest.TestCase):
    def test_unknown_backend(self):
        tool = TerminalTool()
        res = tool.run("echo x", env_type="grid")
        self.assertEqual(res.exit_code, 127)
        self.assertEqual(res.stdout, "")
        self.assertIn("未配置后端", res.stderr)

    def test_output_truncation(self):
        tool = TerminalTool(max_output_chars=200)
        big = "x" * 1000
        res = tool.run(f"echo {big}")
        self.assertTrue(res.truncated)
        self.assertLessEqual(len(res.stdout), 200)
        self.assertIn("truncated", res.stdout)

    def test_process_log(self):
        backend = FakeContainerBackend()
        tool = TerminalTool({"docker": backend})
        tool.run("echo logme", env_type="docker")
        self.assertEqual(tool.process_log[-1]["command"], "echo logme")
        self.assertEqual(tool.process_log[-1]["backend"], "docker")

    def test_backends_registry_constant(self):
        self.assertEqual(BACKENDS, ("local", "docker", "ssh", "daytona", "modal",
                                    "singularity", "vercel_sandbox"))


if __name__ == "__main__":
    unittest.main()
