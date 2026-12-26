#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_12_generator_chat.py —— 第 12 章 生成器：MockChatGenerator 的四种模式、流式、meta 与错误路径

对应章节：第 12 章（ChatGenerator）
真实源码：haystack/components/generators/chat/mock.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_12_generator_chat.py

本章关键事实（已实测）：
  1. 四种模式：responses=固定串 / 列表轮转；response_fn(messages[, tools]) 动态生成；都不给 → echo 最后一条
     有文本的消息；messages 可以是 list[str]（被当 user 消息）。
  2. 回复 meta：{model, index, finish_reason, usage{prompt_tokens, completion_tokens, total_tokens}}。
  3. 流式：按词切 StreamingChunk 逐个回调，拼起来等于回复原文；最后一个 chunk 带 finish_reason。
  4. 互斥与校验：responses 与 response_fn 不能同时给；responses 里的 ChatMessage 必须是 assistant 角色。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import ChatMessage, MockChatGenerator, StreamingChunk, Tool, ToolCall  # noqa: E402


def main() -> None:
    section("1. 固定回复与列表轮转")
    g_fixed = MockChatGenerator(responses="铜价按季度调价联动 50%。")
    kv("固定回复", g_fixed.run(messages=[ChatMessage.from_user("铜价怎么调价？")])["replies"][0].text)
    g_cycle = MockChatGenerator(responses=["A：第一次", "B：第二次"])
    texts = [g_cycle.run(messages=[ChatMessage.from_user("q")])["replies"][0].text for _ in range(3)]
    kv("列表轮转 3 次", texts)
    kv("messages 传 list[str]", g_fixed.run(messages=["问题是字符串"])["replies"][0].text)

    section("2. Echo 模式（不给 responses 也不给 response_fn）")
    g_echo = MockChatGenerator()
    r = g_echo.run(messages=[ChatMessage.from_user("请改写：铜价"), ChatMessage.from_assistant("中间回复"), ChatMessage.from_user("最后一条用户消息")])
    kv("回显最后一条有文本的消息", r["replies"][0].text)
    kv("全空消息 → replies 为空", g_echo.run(messages=[ChatMessage.from_user("")]))

    section("3. response_fn：读到 messages 与 tools 两个参数")
    seen: dict = {}

    def fn(messages, tools=None):
        seen["n_messages"] = len(messages)
        seen["tool_names"] = [t.name for t in tools] if tools else None
        return f"收到 {len(messages)} 条消息，工具 {len(tools or [])} 个"

    g_fn = MockChatGenerator(response_fn=fn)
    tools = [Tool(name="calc_bom", description="算 BOM", parameters={"type": "object", "properties": {}, "required": []}, function=lambda: 0)]
    kv("response_fn 输出", g_fn.run(messages=[ChatMessage.from_user("算 BOM")], tools=tools)["replies"][0].text)
    kv("response_fn 实际看到的参数", seen)
    g_fn1 = MockChatGenerator(response_fn=lambda messages: "只收 messages 的单参函数")
    kv("单参 response_fn", g_fn1.run(messages=[ChatMessage.from_user("x")])["replies"][0].text)

    section("4. meta：model / index / finish_reason / usage")
    reply = MockChatGenerator(responses="铜价联动 50%", model="mock-chat-1", meta={"provider": "offline"}).run(messages=[ChatMessage.from_user("铜价 联动 比例 是多少 呢")])["replies"][0]
    kv("回复角色", reply.role.value)
    kv("回复 meta", reply.meta)
    kv("断言：usage 是词数估计（无 tokenizer）", reply.meta["usage"]["prompt_tokens"] == len("铜价 联动 比例 是多少 呢".split()))

    section("5. 工具调用回复与 finish_reason")
    tc = ToolCall(tool_name="calc_bom", arguments={"qty": 100}, id="call_1")
    g_tc = MockChatGenerator(responses=[ChatMessage.from_assistant(tool_calls=[tc])])
    tc_reply = g_tc.run(messages=[ChatMessage.from_user("算 BOM")])["replies"][0]
    kv("tool_calls 内容", [(t.tool_name, t.arguments, t.id) for t in tc_reply.tool_calls])
    kv("finish_reason", tc_reply.meta["finish_reason"])
    kv("text（无文本块）", tc_reply.text)

    section("6. 流式：StreamingChunk 回调")
    chunks: list[StreamingChunk] = []
    MockChatGenerator(responses="铜价 按 季度 调价 联动 50%").run(messages=[ChatMessage.from_user("q")], streaming_callback=chunks.append)
    kv("chunk 个数 / 每个 content", (len(chunks), [c.content for c in chunks]))
    kv("拼接 == 原文", "".join(c.content for c in chunks) == "铜价 按 季度 调价 联动 50%")
    kv("首 chunk start=True，尾 chunk finish_reason", (chunks[0].start, chunks[0].index, chunks[-1].finish_reason))
    kv("chunk meta 含 component_info", chunks[0].meta.get("component_info"))

    section("7. 错误路径")
    for label, fn in [
        ("responses 与 response_fn 同时给", lambda: MockChatGenerator(responses="x", response_fn=lambda m: "y")),
        ("responses=[]", lambda: MockChatGenerator(responses=[])),
        ("responses 含 user 角色 ChatMessage", lambda: MockChatGenerator(responses=[ChatMessage.from_user("我是用户")])),
        ("delay<0", lambda: MockChatGenerator(responses="x", delay=-1)),
        ("run 传 dict 消息", lambda: g_fixed.run(messages=[{"role": "user"}])),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:76]}")

    section("8. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.components.generators.chat import MockChatGenerator as RMockChatGenerator
        from haystack.dataclasses import ChatMessage as RChatMessage, ToolCall as RToolCall

        rg = RMockChatGenerator(responses=["A：第一次", "B：第二次"])
        rtexts = [rg.run(messages=[RChatMessage.from_user("q")])["replies"][0].text for _ in range(3)]
        kv("断言：列表轮转一致", rtexts == texts)
        rreply = RMockChatGenerator(responses="铜价联动 50%", model="mock-chat-1", meta={"provider": "offline"}).run(messages=[RChatMessage.from_user("铜价 联动 比例 是多少 呢")])["replies"][0]
        kv("断言：meta 一致", rreply.meta == reply.meta)
        r_echo = RMockChatGenerator().run(messages=[RChatMessage.from_user("最后一条用户消息")])["replies"][0].text
        kv("断言：echo 一致", r_echo == "最后一条用户消息")
        rchunks = []
        RMockChatGenerator(responses="铜价 按 季度 调价 联动 50%").run(messages=[RChatMessage.from_user("q")], streaming_callback=rchunks.append)
        kv("断言：流式 chunk 内容一致", [c.content for c in rchunks] == [c.content for c in chunks])
        kv("断言：流式 chunk 个数与首尾标记一致", (len(rchunks), rchunks[0].start, rchunks[-1].finish_reason) == (len(chunks), chunks[0].start, chunks[-1].finish_reason))
        rtc = RMockChatGenerator(responses=[RChatMessage.from_assistant(tool_calls=[RToolCall(tool_name="calc_bom", arguments={"qty": 100}, id="call_1")])]).run(messages=[RChatMessage.from_user("算 BOM")])["replies"][0]
        kv("断言：tool_calls 回复一致", [(t.tool_name, t.arguments, t.id, rtc.meta["finish_reason"]) for t in rtc.tool_calls] == [(t.tool_name, t.arguments, t.id, tc_reply.meta["finish_reason"]) for t in tc_reply.tool_calls])
        kv("真实侧 echo 全空消息", RMockChatGenerator().run(messages=[RChatMessage.from_user("")]))
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("9. 小结")
    kv("断言：四种模式都可用", texts[0] == "A：第一次" and reply.text == "铜价联动 50%" and r["replies"][0].text.startswith("最后一条"))
    kv("断言：chunk 拼接还原原文", "".join(c.content for c in chunks) == "铜价 按 季度 调价 联动 50%")
    kv("断言：工具调用回复 finish_reason=tool_calls", tc_reply.meta["finish_reason"] == "tool_calls")


if __name__ == "__main__":
    main()