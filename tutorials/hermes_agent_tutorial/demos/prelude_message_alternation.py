#!/usr/bin/env python3
"""prelude_message_alternation.py —— 前置课 0.3：内部统一消息格式与严格角色交替校验。

对应：run_agent.py / agent/conversation_loop.py 的 list[dict] 消息；agent/anthropic_message_convert.py、
agent/codex_responses_adapter.py 的 wire 转换前置约束。
"""
from __future__ import annotations

from _support import kv, section

from mini_hermes import message as M
from mini_hermes import validate_alternation

section("1. 合法序列：system → user → assistant(tool_calls) → tool → assistant")
legal = [
    M.system("You are Hermes."),
    M.user("帮我算 1+1"),
    M.assistant(None, [M.tool_call("c1", "calc", {"expr": "1+1"})]),
    M.tool_result("c1", "calc", "2"),
    M.assistant("答案是 2"),
]
kv("errors", validate_alternation(legal))

section("2. 连续两条 user（R5）")
bad_user = [M.system("s"), M.user("第一句"), M.user("第二句"), M.assistant("好")]
kv("errors", validate_alternation(bad_user))

section("3. tool 消息顺序与 tool_call id 不匹配（R3）")
bad_order = [
    M.system("s"), M.user("q"),
    M.assistant(None, [M.tool_call("c1", "a", {}), M.tool_call("c2", "b", {})]),
    M.tool_result("c2", "b", "2"),
    M.tool_result("c1", "a", "1"),
    M.assistant("done"),
]
kv("errors", validate_alternation(bad_order))

section("4. 孤立 tool 消息（R4）")
orphan = [M.system("s"), M.user("q"), M.tool_result("c9", "a", "1"), M.assistant("done")]
kv("errors", validate_alternation(orphan))

section("5. 结尾是 tool_calls 没有最终答复（R6）")
unfinished = [M.system("s"), M.user("q"), M.assistant(None, [M.tool_call("c1", "a", {})])]
kv("errors", validate_alternation(unfinished))

section("6. 推理内容放 reasoning 字段，不占 content")
msg = M.assistant("最终答复", reasoning="先想一下再答")
kv("keys", sorted(msg.keys()))
kv("content", msg["content"])
kv("reasoning", msg["reasoning"])

section("7. tool_pairs：压缩边界不能切开的区间")
paired = [
    M.user("u1"), M.assistant("a1"), M.user("u2"),
    M.assistant(None, [M.tool_call("c1", "t", {}), M.tool_call("c2", "t", {})]),
    M.tool_result("c1", "t", "r1"), M.tool_result("c2", "t", "r2"),
    M.assistant("a2"),
]
kv("tool_pairs", M.tool_pairs(paired))
kv("estimate_tokens > 0", M.estimate_tokens(paired) > 0)