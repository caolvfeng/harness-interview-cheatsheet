"""模型层：ScriptedChatModel、FallbackChatModel、ModelRegistry 契约测试。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.messages import AIMessage, HumanMessage, ToolCall  # noqa: E402
from mini_deerflow.models import (  # noqa: E402
    FallbackChatModel,
    ModelError,
    ModelRegistry,
    ModelSpec,
    ScriptedChatModel,
)


def _human(text: str = "hi") -> list[HumanMessage]:
    return [HumanMessage(content=text)]


class TestScriptedChatModel(unittest.TestCase):
    def test_script_order_dict_reply_and_callable(self):
        model = ScriptedChatModel(
            [
                AIMessage(content="first"),
                {
                    "content": "calling tool",
                    "tool_calls": [{"id": "c1", "name": "echo", "args": {"text": "x"}}],
                },
            ]
        )
        r1 = model.call(_human())
        self.assertEqual(r1.content, "first")
        r2 = model.call(_human(), [{"name": "echo"}])
        self.assertIsInstance(r2, AIMessage)
        self.assertEqual(len(r2.tool_calls), 1)
        self.assertIsInstance(r2.tool_calls[0], ToolCall)
        self.assertEqual(r2.tool_calls[0].id, "c1")
        self.assertEqual(r2.tool_calls[0].args, {"text": "x"})
        self.assertEqual(r2.finish_reason, "tool_calls")

        seen = {}

        def dynamic(messages, tools):
            seen["roles"] = [m.role for m in messages]
            seen["tools"] = [t.get("name") for t in tools]
            return AIMessage(content="dynamic")

        model2 = ScriptedChatModel([dynamic])
        reply = model2.call(_human("ctx"), [{"name": "echo"}])
        self.assertEqual(reply.content, "dynamic")
        self.assertEqual(seen["roles"], ["human"])
        self.assertEqual(seen["tools"], ["echo"])

    def test_usage_defaults_exhaustion_and_default_reply(self):
        model = ScriptedChatModel([AIMessage(content="hello world")])
        reply = model.call(_human("hello"))
        self.assertIn("input_tokens", reply.usage)
        self.assertIn("output_tokens", reply.usage)
        self.assertGreaterEqual(reply.usage["input_tokens"], 1)
        self.assertEqual(reply.finish_reason, "stop")

        exhausted = ScriptedChatModel([])
        with self.assertRaises(ModelError) as ctx:
            exhausted.call(_human())
        self.assertEqual(ctx.exception.code, "script_exhausted")
        self.assertFalse(ctx.exception.retryable)

        default = ScriptedChatModel([], default_reply="fallback text")
        self.assertEqual(default.call(_human()).content, "fallback text")

    def test_fail_with_raises_configured_error(self):
        err = ModelError("upstream_500", "boom", retryable=True)
        model = ScriptedChatModel([], fail_with=err)
        with self.assertRaises(ModelError) as ctx:
            model.call(_human())
        self.assertEqual(ctx.exception.code, "upstream_500")
        self.assertTrue(ctx.exception.retryable)


class TestFallbackChatModel(unittest.TestCase):
    def test_retryable_error_degrades_to_fallback(self):
        primary = ScriptedChatModel([], fail_with=ModelError("rate_limited", "429", retryable=True))
        backup = ScriptedChatModel([AIMessage(content="from-backup")])
        fb = FallbackChatModel("fb", [primary, backup])
        reply = fb.call(_human())
        self.assertEqual(reply.content, "from-backup")
        self.assertEqual(len(fb.attempts), 2)
        self.assertFalse(fb.attempts[0]["ok"])
        self.assertEqual(fb.attempts[0]["code"], "rate_limited")
        self.assertTrue(fb.attempts[1]["ok"])

    def test_non_retryable_and_success_recorded(self):
        primary = ScriptedChatModel([], fail_with=ModelError("bad_request", "400", retryable=False))
        backup = ScriptedChatModel([AIMessage(content="never")])
        fb = FallbackChatModel("fb", [primary, backup])
        with self.assertRaises(ModelError) as ctx:
            fb.call(_human())
        self.assertEqual(ctx.exception.code, "bad_request")
        self.assertEqual(len(fb.attempts), 1)

        ok = ScriptedChatModel([AIMessage(content="ok")])
        fb_ok = FallbackChatModel("fb", [ok])
        self.assertEqual(fb_ok.call(_human()).content, "ok")
        self.assertEqual(fb_ok.attempts, [{"model": "scripted-default", "ok": True}])


class TestModelRegistry(unittest.TestCase):
    def _registry(self) -> ModelRegistry:
        reg = ModelRegistry()
        reg.register(ModelSpec(name="alpha", provider="scripted", max_tokens=4096))
        reg.register(
            ModelSpec(
                name="beta",
                provider="openai",
                api_key_env="OPENAI_API_KEY",
                max_tokens=2048,
                fallbacks=["alpha"],
            )
        )
        return reg

    def test_validate_unknown_fallback(self):
        reg = self._registry()
        reg.specs["beta"].fallbacks = ["ghost"]
        errors = reg.validate()
        self.assertTrue(any("fallback 未注册 ghost" in e for e in errors))

    def test_validate_suspicious_env_and_max_tokens(self):
        reg = self._registry()
        reg.specs["beta"].api_key_env = "MY_CUSTOM_KEY"
        reg.specs["alpha"].max_tokens = 0
        errors = reg.validate()
        self.assertTrue(any("可疑的凭据环境变量名" in e for e in errors))
        self.assertTrue(any("max_tokens 必须为正数" in e for e in errors))

    def test_create_builds_fallback_chain(self):
        reg = self._registry()
        model = reg.create("beta")
        self.assertIsInstance(model, FallbackChatModel)
        self.assertEqual(len(model.candidates), 2)

    def test_resolve_default_and_unknown(self):
        reg = self._registry()
        self.assertEqual(reg.resolve(None, default="alpha"), "alpha")
        self.assertEqual(reg.resolve("beta"), "beta")
        with self.assertRaises(KeyError):
            reg.resolve("ghost")
        with self.assertRaises(KeyError):
            ModelRegistry().resolve(None)

    def test_fallback_cycle_raises(self):
        reg = ModelRegistry()
        reg.register(ModelSpec(name="a", fallbacks=["b"]))
        reg.register(ModelSpec(name="b", fallbacks=["a"]))
        with self.assertRaises(ValueError) as ctx:
            reg.create("a")
        self.assertIn("环", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
