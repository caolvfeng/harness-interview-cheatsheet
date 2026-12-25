"""tests/test_provider.py —— 脚本化模型、wire 转换、模式解析、凭据池与回退链。"""
from __future__ import annotations

import unittest

from mini_hermes import message as M
from mini_hermes.provider import (
    API_MODES, AuthError, CredentialPool, FallbackChain, LLMError, LLMResponse, RateLimitError,
    RuntimeProvider, ScriptedModel, ServerError, from_wire, resolve_api_mode,
    resolve_runtime_provider, to_wire,
)


class _StubImpl:
    """可编排返回/抛错的模型实现替身。"""

    def __init__(self, behavior):
        self.behavior = behavior
        self.calls = []

    def complete(self, request):
        self.calls.append(request)
        item = self.behavior.pop(0) if isinstance(self.behavior, list) else self.behavior
        if isinstance(item, Exception):
            raise item
        return item


def _provider(name: str, impl: _StubImpl, api_mode: str = "chat_completions", pool: CredentialPool | None = None):
    return RuntimeProvider(name=name, model="m", api_mode=api_mode, pool=pool, model_impl=impl)


class TestScriptedModel(unittest.TestCase):
    def test_dict_response(self):
        m = ScriptedModel("t", [{"content": "你好", "usage": {"prompt_tokens": 5, "completion_tokens": 2}}])
        resp = m.complete({"messages": []})
        self.assertEqual(resp.content, "你好")
        self.assertEqual(resp.usage["prompt_tokens"], 5)
        self.assertEqual(resp.provider, "t")

    def test_callable_item(self):
        m = ScriptedModel("t", [lambda req: LLMResponse(content=f"echo:{len(req['messages'])}")])
        self.assertEqual(m.complete({"messages": [M.user("x")]}).content, "echo:1")

    def test_raise_rate_limit(self):
        m = ScriptedModel("t", [{"raise": "rate_limit"}])
        with self.assertRaises(RateLimitError):
            m.complete({"messages": []})

    def test_raise_auth_and_server(self):
        self.assertIsInstance(ScriptedModel("t", [{"raise": "auth"}]).complete.__self__, ScriptedModel)
        with self.assertRaises(AuthError):
            ScriptedModel("t", [{"raise": "auth"}]).complete({"messages": []})
        with self.assertRaises(ServerError):
            ScriptedModel("t", [{"raise": "server"}]).complete({"messages": []})

    def test_script_exhaustion(self):
        m = ScriptedModel("t", [])
        with self.assertRaises(RuntimeError):
            m.complete({"messages": []})

    def test_push_appends(self):
        m = ScriptedModel("t", []).push({"content": "a"}).push({"content": "b"})
        self.assertEqual(m.complete({"messages": []}).content, "a")
        self.assertEqual(m.complete({"messages": []}).content, "b")


class TestToWire(unittest.TestCase):
    def test_chat_completions_strips_extra_fields(self):
        msgs = [M.system("s"), M.user("q"),
                M.assistant("答", reasoning="想")]
        wire = to_wire("chat_completions", msgs)
        self.assertEqual(wire["messages"][0]["role"], "system")
        self.assertNotIn("reasoning", wire["messages"][2])
        self.assertNotIn("reasoning", wire["messages"][1])

    def test_chat_completions_assistant_tool_calls_kept(self):
        tc = M.tool_call("c1", "calc", {"expr": "1"})
        msgs = [M.assistant(None, [tc])]
        wire = to_wire("chat_completions", msgs)
        self.assertEqual(wire["messages"][0]["tool_calls"], [tc])

    def test_codex_responses_shapes(self):
        msgs = [M.system("s"), M.user("你好"),
                M.assistant(None, [M.tool_call("c1", "calc", {"expr": "1+1"})]),
                M.tool_result("c1", "calc", "2"), M.assistant("答案 2")]
        wire = to_wire("codex_responses", msgs)
        roles = [i["role"] if "role" in i else i["type"] for i in wire["input"]]
        self.assertIn("developer", roles)
        self.assertIn("user", roles)
        self.assertIn("function_call", roles)
        self.assertIn("function_call_output", roles)

    def test_anthropic_system_split_and_tool_result_merge(self):
        msgs = [M.system("sys"),
                M.assistant(None, [M.tool_call("c1", "a", {}), M.tool_call("c2", "a", {})]),
                M.tool_result("c1", "a", "r1"), M.tool_result("c2", "a", "r2")]
        wire = to_wire("anthropic_messages", msgs)
        self.assertEqual(wire["system"], "sys")
        # assistant(tool_use) 之后，两条 tool 结果合并进同一条 user 消息
        self.assertEqual(len(wire["messages"]), 2)
        self.assertEqual(wire["messages"][0]["role"], "assistant")
        blocks = wire["messages"][1]["content"]
        self.assertEqual([b["type"] for b in blocks], ["tool_result", "tool_result"])

    def test_unknown_mode_raises(self):
        with self.assertRaises(ValueError):
            to_wire("bogus", [])

    def test_to_wire_tools_rewrite(self):
        tools = [{"name": "t", "description": "d", "parameters": {"type": "object"}}]
        wire = to_wire("chat_completions", [M.user("q")], tools)
        self.assertEqual(wire["tools"][0]["type"], "function")


class TestFromWire(unittest.TestCase):
    def test_chat_completions(self):
        wire = {"choices": [{"message": {"content": "hi", "reasoning_content": "想"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 3}}
        resp = from_wire("chat_completions", wire)
        self.assertEqual(resp.content, "hi")
        self.assertEqual(resp.reasoning, "想")
        self.assertEqual(resp.usage["prompt_tokens"], 10)

    def test_codex_responses(self):
        output = [
            {"type": "message", "content": [{"type": "output_text", "text": "你好"}]},
            {"type": "function_call", "call_id": "c1", "name": "calc", "arguments": "{}"},
            {"type": "reasoning", "summary": [{"text": "想"}]},
        ]
        wire = {"output": output, "usage": {"input_tokens": 7, "output_tokens": 2}}
        resp = from_wire("codex_responses", wire)
        self.assertEqual(resp.content, "你好")
        self.assertEqual(len(resp.tool_calls), 1)
        self.assertEqual(resp.reasoning, "想")
        self.assertEqual(resp.usage["completion_tokens"], 2)

    def test_anthropic_messages(self):
        wire = {"content": [
            {"type": "text", "text": "答"},
            {"type": "tool_use", "id": "c1", "name": "t", "input": {"k": "v"}},
            {"type": "thinking", "thinking": "推敲"},
        ], "usage": {"input_tokens": 9, "output_tokens": 4}, "stop_reason": "end_turn"}
        resp = from_wire("anthropic_messages", wire)
        self.assertEqual(resp.content, "答")
        self.assertEqual(resp.reasoning, "推敲")
        self.assertEqual(len(resp.tool_calls), 1)

    def test_from_wire_unknown_mode(self):
        with self.assertRaises(ValueError):
            from_wire("bogus", {})


class TestResolveApiMode(unittest.TestCase):
    def test_explicit(self):
        self.assertEqual(resolve_api_mode("anthropic_messages"), ("anthropic_messages", "explicit"))
        with self.assertRaises(ValueError):
            resolve_api_mode("nope")

    def test_provider_map(self):
        self.assertEqual(resolve_api_mode(None, provider="anthropic")[0], "anthropic_messages")
        self.assertEqual(resolve_api_mode(None, provider="codex")[0], "codex_responses")
        self.assertEqual(resolve_api_mode(None, provider="openrouter")[0], "chat_completions")

    def test_base_url_heuristic(self):
        self.assertEqual(resolve_api_mode(None, base_url="https://api.anthropic.com/v1")[0], "anthropic_messages")
        self.assertEqual(resolve_api_mode(None, base_url="https://x/responses")[0], "codex_responses")
        self.assertEqual(resolve_api_mode(None, base_url="https://api.deepseek.com/v1")[1], "default")

    def test_default_when_no_url(self):
        mode, basis = resolve_api_mode()
        self.assertEqual(basis, "default")
        self.assertIn(mode, API_MODES)


class TestCredentialPool(unittest.TestCase):
    def test_current_label(self):
        pool = CredentialPool(["k1", "k2"], label="openai")
        self.assertEqual(pool.current().label, "openai#1")

    def test_refresh_rotates(self):
        pool = CredentialPool(["k1", "k2"])
        pool.credentials[0].status = "expired"
        cur = pool.refresh()
        self.assertEqual(cur.key, "k2")
        self.assertEqual(pool.refreshes, 1)

    def test_refresh_none_when_all_expired(self):
        pool = CredentialPool(["k1"])
        pool.credentials[0].status = "expired"
        self.assertIsNone(pool.refresh())


class TestFallbackChain(unittest.TestCase):
    def test_primary_ok(self):
        impl = _StubImpl([LLMResponse(content="主答")])
        chain = FallbackChain(_provider("primary", impl))
        resp = chain.complete([M.user("q")], [])
        self.assertEqual(resp.content, "主答")
        self.assertEqual(chain.final_provider, "primary")
        self.assertEqual(chain.attempts[-1]["outcome"], "ok")

    def test_rate_limit_falls_back(self):
        p1 = _StubImpl([RateLimitError("429")])
        p2 = _StubImpl([LLMResponse(content="兜底")])
        chain = FallbackChain(_provider("p1", p1), [_provider("p2", p2)])
        resp = chain.complete([M.user("q")], [])
        self.assertEqual(resp.content, "兜底")
        self.assertEqual(chain.final_provider, "p2")
        self.assertEqual(chain.switches, 1)
        self.assertEqual(chain.attempts[0]["outcome"], "rate_limit")

    def test_auth_refresh_then_ok_same_provider(self):
        pool = CredentialPool(["k1", "k2"])
        impl = _StubImpl([AuthError("401"), LLMResponse(content="刷新后成功")])
        chain = FallbackChain(_provider("p", impl, pool=pool))
        resp = chain.complete([M.user("q")], [])
        self.assertEqual(resp.content, "刷新后成功")
        self.assertTrue(any(a["outcome"] == "auth" for a in chain.attempts))

    def test_auth_no_pool_switches(self):
        p1 = _StubImpl([AuthError("401")])
        p2 = _StubImpl([LLMResponse(content="换家")])
        chain = FallbackChain(_provider("p1", p1), [_provider("p2", p2)])
        resp = chain.complete([M.user("q")], [])
        self.assertEqual(resp.content, "换家")
        self.assertEqual(chain.final_provider, "p2")

    def test_all_providers_fail(self):
        p1 = _StubImpl([ServerError("500")])
        p2 = _StubImpl([RateLimitError("429")])
        chain = FallbackChain(_provider("p1", p1), [_provider("p2", p2)])
        with self.assertRaises(LLMError):
            chain.complete([M.user("q")], [])
        self.assertEqual(len(chain.attempts), 2)

    def test_runtime_provider_complete_sets_name(self):
        impl = _StubImpl([LLMResponse(content="x")])
        prov = _provider("rp", impl)
        resp = prov.complete([M.user("q")], [])
        self.assertEqual(resp.provider, "rp")

    def test_resolve_runtime_provider_pool(self):
        prov = resolve_runtime_provider("anthropic", "claude-x", keys=["k1", "k2"])
        self.assertEqual(prov.api_mode, "anthropic_messages")
        self.assertIsNotNone(prov.pool)
        self.assertEqual(prov.pool.current().key, "k1")


if __name__ == "__main__":
    unittest.main()
