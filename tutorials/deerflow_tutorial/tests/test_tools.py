"""工具注册表：注册、来源分组、schema 校验、错误包装、幂等回执与审批。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.tools import (  # noqa: E402
    Tool,
    ToolError,
    ToolRegistry,
    ToolResult,
    calculator_tool,
    echo_tool,
    validate_arguments,
    ToolValidationError,
)


def _schema(props=None, required=None, additional=False):
    return {
        "type": "object",
        "properties": props or {"text": {"type": "string"}},
        "required": required or [],
        "additionalProperties": additional,
    }


def _registry_with_tools() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(echo_tool())
    reg.register(calculator_tool())
    deferred = Tool(
        name="deep_search",
        description="deferred full text search engine",
        parameters=_schema({"query": {"type": "string"}}),
        handler=lambda args, ctx: "ok",
        source="configured",
        deferred=True,
        tags=("search",),
    )
    reg.register(deferred)
    return reg


class TestRegisterAndDiscovery(unittest.TestCase):
    def test_duplicate_register_replaces(self):
        reg = ToolRegistry()
        reg.register(echo_tool())
        with self.assertRaises(ValueError):
            reg.register(echo_tool())
        replacement = Tool(name="echo", description="revised", parameters=_schema(), handler=lambda a, c: "v2", source="builtin")
        reg.register(replacement, replace=True)
        self.assertEqual(reg.get("echo").description, "revised")

    def test_by_source_groups_names(self):
        reg = _registry_with_tools()
        grouped = reg.by_source()
        self.assertIn("builtin", grouped)
        self.assertIn("echo", grouped["builtin"])
        self.assertIn("calculator", grouped["builtin"])

    def test_schemas_deferred_filter_and_search(self):
        reg = _registry_with_tools()
        self.assertNotIn("deep_search", reg.names())
        self.assertIn("echo", reg.names())
        self.assertIn("deep_search", reg.names(include_deferred=True))
        self.assertTrue(any(s["name"] == "deep_search" for s in reg.schemas(include_deferred=True)))

        deferred2 = Tool(
            name="remote_lookup",
            description="lookup remote records",
            parameters=_schema({"q": {"type": "string"}}),
            handler=lambda a, c: "x",
            deferred=True,
            tags=("data",),
        )
        reg.register(deferred2)
        hits = reg.search("search", limit=5)
        self.assertEqual(hits[0]["name"], "deep_search")
        self.assertTrue(all(h["score"] >= 1 for h in hits))

    def test_unknown_tool_invoke_fails(self):
        reg = _registry_with_tools()
        result = reg.invoke("ghost", {})
        self.assertFalse(result.ok)
        self.assertEqual(result.error["code"], "tool_not_found")


class TestArgumentValidation(unittest.TestCase):
    def setUp(self):
        self.schema = {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "op": {"type": "string", "enum": ["add", "div"]},
            },
            "required": ["a", "op"],
            "additionalProperties": False,
        }

    def test_missing_required_and_type_mismatch(self):
        with self.assertRaises(ToolValidationError) as ctx:
            validate_arguments({"a": 1}, self.schema)
        self.assertIn("缺少必填字段", ctx.exception.details["violations"][0])
        with self.assertRaises(ToolValidationError):
            validate_arguments({"a": "not-a-number", "op": "add"}, self.schema)

    def test_extra_field_and_enum_violation(self):
        with self.assertRaises(ToolValidationError) as ctx:
            validate_arguments({"a": 1, "op": "add", "spoof": 1}, self.schema)
        self.assertTrue(any("不允许的额外字段" in v for v in ctx.exception.details["violations"]))
        with self.assertRaises(ToolValidationError):
            validate_arguments({"a": 1, "op": "sqrt"}, self.schema)

    def test_valid_arguments_pass(self):
        validate_arguments({"a": 1, "op": "add"}, self.schema)


class TestToolExecution(unittest.TestCase):
    def test_handler_errors_become_failed_result(self):
        def tool_error(args, ctx):
            raise ToolError("db_down", "数据库不可用", retryable=False)

        def boom(args, ctx):
            raise RuntimeError("kaboom")

        reg = ToolRegistry()
        reg.register(Tool(name="db", description="db", parameters=_schema(), handler=tool_error))
        reg.register(Tool(name="boom", description="b", parameters=_schema(), handler=boom))

        r1 = reg.invoke("db", {})
        self.assertFalse(r1.ok)
        self.assertEqual(r1.error["code"], "db_down")
        r2 = reg.invoke("boom", {})
        self.assertFalse(r2.ok)
        self.assertEqual(r2.error["code"], "tool_execution_failed")
        self.assertIn("RuntimeError", r2.error["message"])

    def test_idempotent_call_id_caches_and_runs_handler_once(self):
        calls = []

        def counter(args, ctx):
            calls.append(args["n"])
            return f"n={args['n']}"

        reg = ToolRegistry()
        reg.register(Tool(name="count", description="c", parameters=_schema({"n": {"type": "integer"}}), handler=counter))
        r1 = reg.invoke("count", {"n": 7}, call_id="req-1")
        r2 = reg.invoke("count", {"n": 99}, call_id="req-1")
        self.assertTrue(r1.ok)
        self.assertEqual(r2.content, r1.content)
        self.assertEqual(calls, [7])
        self.assertEqual(reg.receipts["req-1"].content, r1.content)
        cached_log = [e for e in reg.call_log if e["call_id"] == "req-1"]
        self.assertFalse(cached_log[0]["cached"])
        self.assertTrue(cached_log[1]["cached"])

    def test_requires_approval_denied_then_approved(self):
        reg = ToolRegistry()
        guarded = Tool(
            name="guarded",
            description="g",
            parameters=_schema(),
            handler=lambda a, c: "secret",
            requires_approval=True,
        )
        reg.register(guarded)
        denied = reg.invoke("guarded", {})
        self.assertFalse(denied.ok)
        self.assertEqual(denied.error["code"], "approval_required")
        approved = reg.invoke("guarded", {}, approval="approved")
        self.assertTrue(approved.ok)
        self.assertEqual(approved.content, "secret")

    def test_calculator_zero_division_and_receipts(self):
        reg = ToolRegistry()
        reg.register(calculator_tool())
        result = reg.invoke("calculator", {"a": 1, "b": 0, "op": "div"}, call_id="fail-1")
        self.assertFalse(result.ok)
        self.assertEqual(result.error["code"], "division_by_zero")
        self.assertIn("fail-1", reg.receipts)
        self.assertFalse(reg.receipts["fail-1"].ok)


if __name__ == "__main__":
    unittest.main()
