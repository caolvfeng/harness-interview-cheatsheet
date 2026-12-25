"""tests/test_misc_edges.py —— 剩余导出 API、默认行为与边界值补充用例。"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes import message as M
from mini_hermes.execution import ExecResult, FakeContainerBackend
from mini_hermes.memory import MemoryProvider
from mini_hermes.provider import RuntimeProvider, CredentialPool
from mini_hermes.registry import ToolRegistry
from mini_hermes.session import SessionStore
from mini_hermes.cron import CronFire
from mini_hermes.persona import load_context_files


class TestExecResultOneLine(unittest.TestCase):
    def test_one_line_truncates(self):
        res = ExecResult(command="echo x", backend="local", exit_code=0, stdout="y" * 200)
        line = res.one_line()
        self.assertIn("local", line)
        self.assertLessEqual(len(line), 120)

    def test_fake_container_one_line(self):
        res = FakeContainerBackend().run("echo hi")
        self.assertIn("docker", res.one_line())


class _ConcreteProvider(MemoryProvider):
    def system_prompt_block(self):
        return ""

    def prefetch(self, query, *, session_id=""):
        return ""


class TestMemoryProviderDefaults(unittest.TestCase):
    def test_defaults(self):
        p = _ConcreteProvider()
        self.assertTrue(p.is_available())
        self.assertEqual(p.get_tool_schemas(), [])
        p.initialize("s1")
        p.sync_turn("u", "a", session_id="s1")
        p.on_turn_start(1, "m")
        p.shutdown()
        with self.assertRaises(KeyError):
            p.handle_tool_call("ghost", {})


class TestRuntimeProviderLabel(unittest.TestCase):
    def test_label_without_pool(self):
        prov = RuntimeProvider(name="n", model="m", model_impl=None)
        self.assertEqual(prov.credential_label(), "-")

    def test_label_with_pool(self):
        prov = RuntimeProvider(name="n", model="m", pool=CredentialPool(["k1"], "openai"))
        self.assertEqual(prov.credential_label(), "openai#1")


class TestRegistryDescribe(unittest.TestCase):
    def test_describe_lists_tools(self):
        reg = ToolRegistry()
        reg.register("alpha", description="甲", handler=lambda: "x")
        desc = reg.describe()
        self.assertEqual(desc[0]["name"], "alpha")
        self.assertTrue(desc[0]["check"])
        self.assertEqual(desc[0]["source"], "builtin")


class TestSessionRootOf(unittest.TestCase):
    def test_root_of_missing_session(self):
        store = SessionStore(Path(mkdtemp()) / "s.db")
        try:
            self.assertEqual(store.root_of("ghost"), "ghost")
        finally:
            store.close()

    def test_root_of_chain(self):
        store = SessionStore(Path(mkdtemp()) / "s.db")
        try:
            parent = store.create_session(title="父")
            child = store.create_child_session(parent, "摘要")
            self.assertEqual(store.root_of(child), parent)
        finally:
            store.close()


class TestCronFireOneLine(unittest.TestCase):
    def test_one_line(self):
        fire = CronFire(job_id="j1", name="周报", fired_at=1_700_000_000.0, session_id="s1",
                        status="ok", output="o", delivered_to="local", history_len=2,
                        iterations=1, next_run=1_700_000_060.0)
        line = fire.one_line()
        self.assertIn("status=ok", line)
        self.assertIn("history=2", line)


class TestMessageHelpers(unittest.TestCase):
    def test_content_text_list_with_non_dict(self):
        msg = {"content": ["甲", {"type": "text", "text": "乙"}, 5]}
        # 非 dict 块被跳过
        self.assertEqual(M.content_text(msg), "乙")

    def test_assistant_texts_empty(self):
        self.assertEqual(M.assistant_texts([M.user("q")]), [])


class TestContextFilesEmptyCwd(unittest.TestCase):
    def test_max_chars_zero_yields_empty(self):
        cwd = Path(mkdtemp())
        (cwd / "AGENTS.md").write_text("abcdef", encoding="utf-8")
        found = load_context_files(cwd, max_chars=0)
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
