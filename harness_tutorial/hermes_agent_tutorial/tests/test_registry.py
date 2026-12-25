"""tests/test_registry.py —— 工具注册表：注册、TTL 可用性门控、统一错误包装与发现流程。"""
from __future__ import annotations

import types
import unittest

from mini_hermes.registry import (
    AGENT_LOOP_TOOLS, MissingRegistrationError, ToolRegistry, ToolResult,
)


def _ok(text: str = "hello") -> str:
    return f"OK:{text}"


class TestRegister(unittest.TestCase):
    def setUp(self):
        self.reg = ToolRegistry()

    def test_register_and_dispatch(self):
        self.reg.register("echo", description="回显", handler=_ok)
        res = self.reg.dispatch("echo", {"text": "x"})
        self.assertIsInstance(res, ToolResult)
        self.assertTrue(res.ok)
        self.assertEqual(res.content, "OK:x")

    def test_decorator(self):
        reg = ToolRegistry()

        @reg.tool("double", description="翻倍")
        def double(n: int) -> str:
            return str(int(n) * 2)

        res = reg.dispatch("double", {"n": 21})
        self.assertTrue(res.ok)
        self.assertEqual(res.content, "42")

    def test_duplicate_registration_raises(self):
        self.reg.register("dup", description="x", handler=_ok)
        with self.assertRaises(ValueError):
            self.reg.register("dup", description="x", handler=_ok)

    def test_unregister(self):
        self.reg.register("tmp", description="x", handler=_ok)
        self.assertTrue(self.reg.unregister("tmp"))
        self.assertFalse(self.reg.unregister("tmp"))
        res = self.reg.dispatch("tmp")
        self.assertFalse(res.ok)

    def test_schemas(self):
        self.reg.register("a", description="甲", handler=_ok,
                          parameters={"type": "object", "properties": {"x": {"type": "string"}}})
        schemas = self.reg.schemas(["a"])
        self.assertEqual(len(schemas), 1)
        self.assertEqual(schemas[0]["name"], "a")
        self.assertIn("parameters", schemas[0])

    def test_schema_default_parameters(self):
        self.reg.register("b", description="乙", handler=_ok)
        schema = self.reg.schema("b")
        self.assertEqual(schema["parameters"], {"type": "object", "properties": {}})


class TestCheckStatus(unittest.TestCase):
    def setUp(self):
        self.reg = ToolRegistry()

    def test_no_check_fn(self):
        self.reg.register("plain", description="x", handler=_ok)
        ok, reason = self.reg.check_status("plain")
        self.assertTrue(ok)
        self.assertEqual(reason, "no_check")

    def test_check_fn_true_false(self):
        self.reg.register("on", description="x", handler=_ok, check_fn=lambda: True)
        self.reg.register("off", description="x", handler=_ok, check_fn=lambda: False)
        self.assertEqual(self.reg.check_status("on")[0], True)
        self.assertEqual(self.reg.check_status("off"), (False, "check_fn_false"))

    def test_check_fn_exception_is_unavailable(self):
        def boom() -> bool:
            raise RuntimeError("down")

        self.reg.register("flaky", description="x", handler=_ok, check_fn=boom)
        ok, reason = self.reg.check_status("flaky")
        self.assertFalse(ok)
        self.assertTrue(reason.startswith("check_fn_error:"))

    def test_check_status_unknown(self):
        self.assertEqual(self.reg.check_status("nope"), (False, "unknown_tool"))

    def test_available_unavailable_lists(self):
        self.reg.register("good", description="x", handler=_ok, check_fn=lambda: True)
        self.reg.register("bad", description="x", handler=_ok, check_fn=lambda: False)
        self.assertEqual(self.reg.available(), ["good"])
        self.assertEqual(self.reg.unavailable(), {"bad": "check_fn_false"})

    def test_check_result_cached_until_clock_advances(self):
        calls = {"n": 0}

        def flaky() -> bool:
            calls["n"] += 1
            return calls["n"] == 1

        self.reg.register("cached", description="x", handler=_ok, check_fn=flaky)
        self.reg.check_status("cached")
        self.reg.check_status("cached")
        self.assertEqual(calls["n"], 1, "TTL 内应命中缓存，不重复调用 check_fn")
        self.reg.clock = 100.0  # 时间推进超过 TTL
        self.reg.check_status("cached")
        self.assertEqual(calls["n"], 2)

    def test_invalidate_checks(self):
        self.reg.register("c", description="x", handler=_ok, check_fn=lambda: False)
        self.reg.invalidate_checks()
        self.assertNotIn("c", self.reg._check_cache)


class TestDispatchWrapping(unittest.TestCase):
    def setUp(self):
        self.reg = ToolRegistry()

    def test_dispatch_unknown(self):
        res = self.reg.dispatch("ghost")
        self.assertFalse(res.ok)
        self.assertIn("未知工具", res.error)

    def test_dispatch_blocked_when_unavailable(self):
        self.reg.register("off", description="x", handler=_ok, check_fn=lambda: False)
        res = self.reg.dispatch("off")
        self.assertFalse(res.ok)
        self.assertIn("当前不可用", res.error)

    def test_type_error_wrapped(self):
        self.reg.register("need_arg", description="x", handler=lambda a: a)
        res = self.reg.dispatch("need_arg", {})  # 缺 a
        self.assertFalse(res.ok)
        self.assertIn("参数错误", res.error)

    def test_generic_exception_wrapped(self):
        def boom(a: str) -> str:
            raise ValueError("boom")

        self.reg.register("boom", description="x", handler=boom)
        res = self.reg.dispatch("boom", {"a": "1"})
        self.assertFalse(res.ok)
        self.assertIn("ValueError", res.error)
        self.assertEqual(self.reg.dispatch_log[-1]["ok"], False)

    def test_handler_non_string_result_strified(self):
        self.reg.register("num", description="x", handler=lambda: 42)
        res = self.reg.dispatch("num")
        self.assertTrue(res.ok)
        self.assertEqual(res.content, "42")

    def test_error_truncation_bound(self):
        def huge(a: str) -> str:
            raise RuntimeError("x" * 5000)

        self.reg.register("huge", description="x", handler=huge)
        res = self.reg.dispatch("huge", {"a": "1"})
        self.assertLessEqual(len(res.error), 2048)


class TestDiscover(unittest.TestCase):
    def _module(self, names: list[str], registered: list[str]) -> types.ModuleType:
        mod = types.SimpleNamespace(TOOL_NAMES=tuple(names))
        mod.register = lambda reg: [reg.register(n, description="x", handler=_ok) for n in registered]
        return mod

    def test_discover_registers_declared(self):
        reg = ToolRegistry()
        mod = self._module(["a", "b"], ["a", "b"])
        out = reg.discover([mod])
        self.assertEqual(out, ["a", "b"])

    def test_discover_missing_registration_raises(self):
        reg = ToolRegistry()
        mod = self._module(["a", "b"], ["a"])  # 声明了 b 却没登记
        with self.assertRaises(MissingRegistrationError):
            reg.discover([mod])

    def test_agent_loop_tools_is_frozen_set(self):
        self.assertEqual(
            AGENT_LOOP_TOOLS, frozenset({"todo_list", "memory", "session_search", "delegate_task"}))


if __name__ == "__main__":
    unittest.main()
