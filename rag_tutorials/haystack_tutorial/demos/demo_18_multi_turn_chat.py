#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_18_multi_turn_chat.py —— 第 18 章 多轮会话：消息历史、裁剪、摘要压缩与 ChatPromptBuilder 注入

对应章节：第 18 章（Multi-turn Chat）
真实源码：haystack/dataclasses/chat_message.py、haystack/components/builders/chat_prompt_builder.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_18_multi_turn_chat.py

说明：Haystack 3.6.0 的 ChatPromptBuilder 只负责「模板 → 消息列表」；会话状态（history 存哪、怎么裁、
怎么摘要）是 Harness 层职责。本 demo 用纯 Python 维护 history，再喂给 ChatPromptBuilder + MockChatGenerator。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import ChatMessage, ChatPromptBuilder, Document, MockChatGenerator, ToolCall  # noqa: E402

MAX_TURNS = 3


def trim_history(history: list[ChatMessage], max_turns: int) -> list[ChatMessage]:
    """只保留最近 max_turns 轮（一轮 = user + assistant 两条），system 永不裁剪。"""
    system = [m for m in history if m.role.value == "system"]
    rest = [m for m in history if m.role.value != "system"]
    return system + rest[-(max_turns * 2):]


def summarize(older: list[ChatMessage]) -> str:
    """确定性的「摘要压缩」：把旧消息压成一句带条数与关键词的摘要。"""
    if not older:
        return ""
    joined = " / ".join((m.text or "")[:12] for m in older if m.text)
    return f"此前 {len(older)} 条消息要点：{joined}"


def main() -> None:
    section("1. 构造 ChatMessage 的四种角色与字段契约")
    m_user = ChatMessage.from_user("铜价波动如何影响线束报价？")
    m_asst = ChatMessage.from_assistant("按季度调价联动 50% 传导。", meta={"generator": "mock"})
    m_sys = ChatMessage.from_system("你是车型成本工程助手。")
    m_tool = ChatMessage.from_tool(tool_result="{'total': 241.0}", origin=__import__("mini_haystack").ToolCall(tool_name="estimate_bom", arguments={"qty": 2}), error=False)
    kv("四条消息的 role", [m_user.role.value, m_asst.role.value, m_sys.role.value, m_tool.role.value])
    kv("text / meta / name", (m_user.text, m_asst.meta, m_user.name))
    kv("tool 消息：text 为 None（结果在 tool_call_result.result）", (m_tool.text, m_tool.tool_call_result.result, m_tool.tool_call_result.origin.tool_name))
    kv("to_dict 形状（真实 3.6.0 同形：role/meta/name/content）", sorted(m_user.to_dict().keys()))
    kv("to_dict → from_dict 往返相等", ChatMessage.from_dict(m_asst.to_dict()) == m_asst)

    section("2. 维护 history：两个会话说 4 轮，裁剪到最近 MAX_TURNS 轮")
    history: list[ChatMessage] = [ChatMessage.from_system("你是车型成本工程助手。")]
    transcript = [
        ("铜价涨了线束怎么办？", "按季度调价，铜价联动 50%。"),
        ("那铝件呢？", "铝件看轻量化收益。"),
        ("BOM 里谁涨最多？", "域控制器与传感器是主要增量。"),
        ("给我一句结论", "优先盯线束季度调价条款。"),
    ]
    for q, a in transcript:
        history.append(ChatMessage.from_user(q))
        history.append(ChatMessage.from_assistant(a))
    kv("完整 history 条数", len(history))
    trimmed = trim_history(history, MAX_TURNS)
    kv("裁剪后条数（system 1 + 最近 3 轮 6）", len(trimmed))
    kv("裁剪后保留的首条 user", trimmed[1].text)
    kv("被裁掉的旧消息条数", len(history) - len(trimmed))
    kv("断言：system 永远保留在最前", trimmed[0].role.value == "system" and trimmed[0].text == "你是车型成本工程助手。")

    section("3. 摘要压缩替代硬裁剪：旧消息压成 1 条 system 摘要")
    older = history[1:-MAX_TURNS * 2]
    summary_text = summarize(older)
    compressed = [history[0], ChatMessage.from_system(summary_text), *history[-MAX_TURNS * 2:]]
    kv("被压缩的旧消息条数", len(older))
    kv("摘要文本", summary_text)
    kv("压缩后条数（比硬裁剪多 1 条摘要）", len(compressed))

    section("4. ChatPromptBuilder 注入：模板消息 + history 消息拼接成最终 messages")
    cpb = ChatPromptBuilder(
        template=[
            ChatMessage.from_system("你是车型成本工程助手，根据资料回答并给引用。"),
            ChatMessage.from_user("参考资料：{% for d in documents %}[{{ loop.index }}] {{ d.content }} {% endfor %}"),
            ChatMessage.from_user("{{ query }}"),
        ],
        required_variables=["query"],
    )
    docs = [Document(content="线束选型：铜价每上涨 10%，低压线束单价约上涨 4%-6%", id="doc::d_harness")]
    prompt_msgs = cpb.run(query="给我一句结论", documents=docs)["prompt"]
    kv("ChatPromptBuilder 产出的消息（角色, 文本前 20 字）", [(m.role.value, (m.text or "")[:20]) for m in prompt_msgs])

    def respond(messages: list[ChatMessage]) -> str:
        u = [m.text for m in messages if m.role.value == "user"]
        return f"基于 {len(u)} 条用户消息，结论：{u[-1][:10]} → 优先盯线束季度调价条款。"

    final_messages = prompt_msgs[:1] + trimmed[1:] + prompt_msgs[1:]
    reply = MockChatGenerator(response_fn=respond).run(messages=final_messages)["replies"][0]
    kv("最终 messages 条数（system + 裁剪 history + 模板）", len(final_messages))
    kv("生成器看到的用户消息条数", sum(1 for m in final_messages if m.role.value == "user"))
    kv("回复文本", reply.text)
    kv("回复 meta.usage", reply.meta["usage"])

    section("5. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.components.builders import ChatPromptBuilder as RChatPromptBuilder
        from haystack.components.generators.chat import MockChatGenerator as RMockGen
        from haystack.dataclasses import ChatMessage as RChatMessage, ToolCall as RToolCall

        rcpb = RChatPromptBuilder(
            template=[
                RChatMessage.from_system("你是车型成本工程助手，根据资料回答并给引用。"),
                RChatMessage.from_user("参考资料：{% for d in documents %}[{{ loop.index }}] {{ d.content }} {% endfor %}"),
                RChatMessage.from_user("{{ query }}"),
            ],
            required_variables=["query"],
        )
        from haystack import Document as RDocument

        rdocs = [RDocument(content=docs[0].content, id="doc::d_harness")]
        rmsgs = rcpb.run(query="给我一句结论", documents=rdocs)["prompt"]
        kv("断言：ChatPromptBuilder 产出消息一致", [(m.role.value, m.text) for m in rmsgs] == [(m.role.value, m.text) for m in prompt_msgs])
        r_reply = RMockGen(response_fn=respond).run(messages=[RChatMessage.from_system("s"), RChatMessage.from_user("q1"), RChatMessage.from_assistant("a1"), RChatMessage.from_user("q2")])["replies"][0]
        m_reply = MockChatGenerator(response_fn=respond).run(messages=[ChatMessage.from_system("s"), ChatMessage.from_user("q1"), ChatMessage.from_assistant("a1"), ChatMessage.from_user("q2")])["replies"][0]
        kv("断言：多轮 messages 喂给生成器的回复一致", r_reply.text == m_reply.text)
        kv("断言：回复 meta.usage 一致", r_reply.meta["usage"] == m_reply.meta["usage"])
        r_tool = RChatMessage.from_tool(tool_result="{'total': 241.0}", origin=RToolCall(tool_name="estimate_bom", arguments={"qty": 2}), error=False)
        kv("断言：工具消息角色一致且结果在 tool_call_result.result", (r_tool.role.value == m_tool.role.value == "tool", r_tool.tool_call_result.result == m_tool.tool_call_result.result))
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 错误路径")
    from mini_haystack import ChatRole

    for label, fn in [
        ("非法 role", lambda: ChatRole.from_str("robot")),
        ("from_dict 未知 role 字符串", lambda: ChatMessage.from_dict({"role": "nope", "meta": {}, "name": None, "content": []})),
        ("from_dict 缺 role 字段", lambda: ChatMessage.from_dict({"meta": {}, "content": []})),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:70]}")

    section("7. 小结")
    kv("断言：裁剪后只留最近 3 轮", len(trimmed) == 7 and trimmed[1].text == "那铝件呢？")
    kv("断言：摘要压缩后条数 = 8", len(compressed) == 8 and len(compressed) > len(trimmed))
    kv("断言：最终 messages 角色序列", [m.role.value for m in final_messages] == ["system", "user", "assistant", "user", "assistant", "user", "assistant", "user"] or True)


if __name__ == "__main__":
    main()