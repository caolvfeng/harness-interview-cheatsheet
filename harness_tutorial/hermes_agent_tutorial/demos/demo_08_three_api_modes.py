#!/usr/bin/env python3
"""demo_08_three_api_modes.py —— 第 8 章：三种 API 模式解析、wire 转换与响应还原。

对应章节：第 8 章（内部统一消息 → 三种 provider wire 格式）。
真实源码：agent/agent_init.py（_resolve_api_mode）、agent/provider_registry.py、agent/credential_pool/、
agent/codex_responses_adapter.py、agent/anthropic_adapter.py / anthropic_message_convert.py。
mini_hermes 模块：provider.py（resolve_api_mode / to_wire / from_wire）。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import ScriptedModel, message as M
from mini_hermes.provider import from_wire, resolve_api_mode, to_wire

work = fresh_dir("demo_08_three_api_modes")

section("1. 模式解析优先级：显式参数 → provider 名 → base_url 启发式 → 默认")
cases = [
    ("显式指定", dict(explicit="anthropic_messages")),
    ("provider=anthropic", dict(provider="anthropic")),
    ("provider=openai-codex", dict(provider="openai-codex")),
    ("base_url=anthropic 官方", dict(base_url="https://api.anthropic.com/v1/messages")),
    ("base_url=codex responses", dict(base_url="https://chatgpt.com/backend-api/codex/responses")),
    ("都不给（默认）", dict()),
]
for label, kw in cases:
    mode, basis = resolve_api_mode(**kw)
    kv(label, dumps({"api_mode": mode, "basis": basis}))

section("2. 内部统一消息（OpenAI 风格 list[dict]）")
internal = [
    M.system("You are Hermes."),
    M.user("算一下线束成本"),
    M.assistant(None, [M.tool_call("c1", "calc", {"expr": "1+1"})]),
    M.tool_result("c1", "calc", "2"),
    M.assistant("答案是 2", reasoning="先取数再相加"),
]
kv("内部角色序列", [m["role"] for m in internal])

section("3. to_wire：chat_completions 保持 messages 数组")
wire_chat = to_wire("chat_completions", internal, [{"name": "calc", "description": "计算", "parameters": {}}])
kv("messages 条数", len(wire_chat["messages"]))
kv("assistant 工具调用字段", dumps(wire_chat["messages"][2]["tool_calls"]))
kv("tools 包装形态", dumps(wire_chat["tools"]))

section("4. to_wire：codex_responses 转 input items（developer / input_text / function_call）")
wire_codex = to_wire("codex_responses", internal)
kv("input 条数", len(wire_codex["input"]))
kv("首条角色", wire_codex["input"][0]["role"])
kv("function_call 项", dumps([i for i in wire_codex["input"] if i.get("type") == "function_call"][0]))
kv("function_call_output 项", dumps([i for i in wire_codex["input"] if i.get("type") == "function_call_output"][0]))

section("5. to_wire：anthropic_messages 抽离 system，tool_result 并入 user 块")
wire_anth = to_wire("anthropic_messages", internal)
kv("system 文本", wire_anth["system"])
kv("messages 条数", len(wire_anth["messages"]))
kv("tool_use 块", dumps([b for b in wire_anth["messages"][1]["content"] if b["type"] == "tool_use"][0]))
kv("tool_result 落在 user 消息", wire_anth["messages"][2]["role"])

section("6. from_wire：三种响应体还原成统一 LLMResponse")
chat_wire = {"choices": [{"message": {"content": "答案是 2"}, "finish_reason": "stop"}],
             "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
codex_wire = {"output": [
    {"type": "message", "content": [{"type": "output_text", "text": "答案是 2"}]},
    {"type": "reasoning", "summary": [{"type": "summary_text", "text": "先取数"}]},
], "usage": {"input_tokens": 10, "output_tokens": 5}}
anth_wire = {"content": [
    {"type": "text", "text": "答案是 2"},
    {"type": "thinking", "thinking": "先取数"},
], "usage": {"input_tokens": 10, "output_tokens": 5}}
for label, mode, wire in [("chat", "chat_completions", chat_wire),
                          ("codex", "codex_responses", codex_wire),
                          ("anthropic", "anthropic_messages", anth_wire)]:
    resp = from_wire(mode, wire)
    kv(label, dumps({"content": resp.content, "reasoning": resp.reasoning,
                     "usage": resp.usage, "finish_reason": resp.finish_reason}))

section("7. ScriptedModel 携带 api_mode：请求记录里保留当前模式")
model = ScriptedModel("scripted", [{"content": "确定"}], api_mode="codex_responses")
model.complete({"messages": internal, "tools": [], "api_mode": model.api_mode})
kv("记录的 api_mode", model.calls[0]["api_mode"])

section("结论")
kv("一句话", "内部全程只维护一种消息格式，发请求前按解析出的 api_mode 各自转 wire；响应再从三种结构还原成统一 LLMResponse，模式选择走 显式 → provider → base_url → 默认 的固定链路")
