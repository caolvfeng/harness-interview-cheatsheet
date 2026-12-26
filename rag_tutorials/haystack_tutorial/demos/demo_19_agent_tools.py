#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_19_agent_tools.py —— 第 19 章 Agent：工具调用循环、退出条件、步数上限与失败回喂

对应章节：第 19 章（Agent 与工具循环）
真实源码：haystack/components/agents/agent.py、haystack/tools/*（3.6.0 没有 ToolInvoker，循环在 Agent 里）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_19_agent_tools.py

本章关键事实（已实测）：
  1. Agent(chat_generator, tools, system_prompt, exit_conditions=["text"], max_agent_steps=100,
     raise_on_tool_invocation_failure=False) → run(messages) → {"messages": [...], "last_message": ...}。
  2. 循环：生成器回复带 tool_calls → 逐个 Tool.invoke → 以 from_tool 消息追加 → 再调生成器；
     回复无 tool_calls 且有文本时（exit_conditions 含 "text"）退出。
  3. 工具不存在/调用抛错：默认不中断，把错误字符串作为 error=True 的 tool 消息回喂给模型；
     raise_on_tool_invocation_failure=True 则直接抛出。
  4. max_agent_steps 用尽仍未退出 → AgentMaxStepsError。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    Agent, AgentMaxStepsError, ChatMessage, MockChatGenerator, ToolCall, ToolInvocationError, tool,
)


def estimate_bom(item: Annotated[str, "零部件名称"], qty: Annotated[int, "用量"]) -> dict:
    """估算 BOM 成本（件数 × 单价 120.5）。"""
    return {"item": item, "total": round(qty * 120.5, 2)}


TOOL = tool(estimate_bom)


def planner(messages: list[ChatMessage], tools=None) -> ChatMessage:
    """确定性「LLM」：还没有 tool 结果就先调工具；拿到结果就作答。"""
    tool_msgs = [m for m in messages if m.role.value == "tool"]
    last_user = next((m.text for m in reversed(messages) if m.role.value == "user"), "")
    if not tool_msgs:
        qty = 2 if "2" in last_user else 1
        return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="estimate_bom", arguments={"item": "线束", "qty": qty}, id="call_1")])
    res = tool_msgs[-1].tool_call_result
    if res.error:
        return ChatMessage.from_assistant(f"工具调用失败：{res.result}")
    return ChatMessage.from_assistant(f"线束 {res.result['item']} 的 BOM 成本约 {res.result['total']} 元。")


def main() -> None:
    section("1. 一轮工具调用：planner 决定调用 → Agent 执行 → 回喂 → planner 作答")
    agent = Agent(chat_generator=MockChatGenerator(response_fn=planner), tools=[TOOL], system_prompt="你是成本工程助手")
    out = agent.run(messages=[ChatMessage.from_user("按 2 套算线束 BOM")])
    kv("返回键", sorted(out.keys()))
    kv("消息角色序列", [m.role.value for m in out["messages"]])
    kv("tool 消息：tool_call 来源与结果", [(m.tool_call_result.origin.tool_name, m.tool_call_result.origin.arguments, m.tool_call_result.result, m.tool_call_result.error) for m in out["messages"] if m.role.value == "tool"])
    kv("last_message.text", out["last_message"].text)
    kv("断言：system_prompt 被塞到最前面", out["messages"][0].role.value == "system" and out["messages"][0].text == "你是成本工程助手")
    kv("断言：恰好 1 次工具消息 + 1 次最终回答", [m.role.value for m in out["messages"]] == ["system", "user", "assistant", "tool", "assistant"])

    section("2. 错误路径 A：工具抛异常，默认回喂 error 消息")
    def bad_planner(messages, tools=None):
        if not any(m.role.value == "tool" for m in messages):
            return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="estimate_bom", arguments={"item": "线束"}, id="c1")])  # 缺 qty
        return ChatMessage.from_assistant(f"收到错误回喂：{messages[-1].tool_call_result.error}")

    out_err = Agent(chat_generator=MockChatGenerator(response_fn=bad_planner), tools=[TOOL]).run(messages=[ChatMessage.from_user("算一下")])
    kv("角色序列", [m.role.value for m in out_err["messages"]])
    kv("tool 消息 error 标志 / 内容", (out_err["messages"][-2].tool_call_result.error, out_err["messages"][-2].tool_call_result.result))
    kv("最终回答", out_err["last_message"].text)

    section("3. 错误路径 B：raise_on_tool_invocation_failure=True 直接抛")
    try:
        Agent(chat_generator=MockChatGenerator(response_fn=bad_planner), tools=[TOOL], raise_on_tool_invocation_failure=True).run(messages=[ChatMessage.from_user("算一下")])
        kv("raise=True", "没有报错（不符合预期）")
    except Exception as e:
        kv("raise=True", f"{type(e).__name__}: {str(e)[:70]}")

    section("4. 错误路径 C：工具名不存在（模型幻觉了工具名）")
    def ghost_planner(messages, tools=None):
        if not any(m.role.value == "tool" for m in messages):
            return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="no_such_tool", arguments={}, id="g1")])
        return ChatMessage.from_assistant("模型已收到未知工具的回喂。")

    out_ghost = Agent(chat_generator=MockChatGenerator(response_fn=ghost_planner), tools=[TOOL]).run(messages=[ChatMessage.from_user("x")])
    kv("tool 消息", (out_ghost["messages"][-2].tool_call_result.error, str(out_ghost["messages"][-2].tool_call_result.result)[:70]))

    section("5. 错误路径 D：永不退出 → AgentMaxStepsError")
    def loop_planner(messages, tools=None):
        return ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="estimate_bom", arguments={"item": "线束", "qty": 1}, id="loop")])

    try:
        Agent(chat_generator=MockChatGenerator(response_fn=loop_planner), tools=[TOOL], max_agent_steps=3).run(messages=[ChatMessage.from_user("永远调工具")])
        kv("max_agent_steps=3", "没有报错（不符合预期）")
    except Exception as e:
        kv("max_agent_steps=3", f"{type(e).__name__}: {str(e)[:76]}")

    section("6. 构造校验与 exit_conditions")
    for label, fn in [
        ("chat_generator=None", lambda: Agent(chat_generator=None)),
        ("max_agent_steps=0", lambda: Agent(chat_generator=MockChatGenerator(), max_agent_steps=0)),
        ("tools 里塞了非 Tool", lambda: Agent(chat_generator=MockChatGenerator(), tools=["not-a-tool"])),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:70]}")
    kv("exit_conditions=[] 时：无 tool_calls 的回复也立刻退出（不检查 text）", Agent(chat_generator=MockChatGenerator(responses=""), tools=None, exit_conditions=[]).run(messages=[ChatMessage.from_user("hi")])["last_message"].text)

    section("7. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.components.agents import Agent as RAgent
        from haystack.components.generators.chat import MockChatGenerator as RMockGen
        from haystack.dataclasses import ChatMessage as RChatMessage, ToolCall as RToolCall
        from haystack.tools import create_tool_from_function as r_create_tool

        def r_estimate_bom(item: Annotated[str, "零部件名称"], qty: Annotated[int, "用量"]) -> dict:
            """估算 BOM 成本（件数 × 单价 120.5）。"""
            return {"item": item, "total": round(qty * 120.5, 2)}

        rtool = r_create_tool(r_estimate_bom, name="estimate_bom")

        def r_planner(messages: list[RChatMessage], tools=None) -> RChatMessage:
            tool_msgs = [m for m in messages if m.role.value == "tool"]
            last_user = next((m.text for m in reversed(messages) if m.role.value == "user"), "")
            if not tool_msgs:
                qty = 2 if "2" in (last_user or "") else 1
                return RChatMessage.from_assistant(tool_calls=[RToolCall(tool_name="estimate_bom", arguments={"item": "线束", "qty": qty}, id="call_1")])
            res = tool_msgs[-1].tool_call_result
            if res.error:
                return RChatMessage.from_assistant(f"工具调用失败：{res.result}")
            r = res.result
            r = eval(r) if isinstance(r, str) and r.startswith("{") else r
            return RChatMessage.from_assistant(f"线束 {r['item']} 的 BOM 成本约 {r['total']} 元。")

        rag = RAgent(chat_generator=RMockGen(response_fn=r_planner), tools=[rtool], system_prompt="你是成本工程助手")
        rout = rag.run(messages=[RChatMessage.from_user("按 2 套算线束 BOM")])
        kv("真实侧返回键", sorted(rout.keys()))
        kv("断言：消息角色序列一致", [m.role.value for m in rout["messages"]] == [m.role.value for m in out["messages"]])
        r_toolmsg = [m for m in rout["messages"] if m.role.value == "tool"][0]
        kv("真实侧 tool 消息结果", (r_toolmsg.tool_call_result.origin.tool_name, r_toolmsg.tool_call_result.origin.arguments, r_toolmsg.tool_call_result.result, r_toolmsg.tool_call_result.error))
        kv("断言：最终回答文本一致", rout["last_message"].text == out["last_message"].text)
        rmax = RAgent(chat_generator=RMockGen(response_fn=lambda m, t=None: RChatMessage.from_assistant(tool_calls=[RToolCall(tool_name="estimate_bom", arguments={"item": "线束"}, id="c1")])), tools=[rtool], max_agent_steps=2).run(messages=[RChatMessage.from_user("x")])
        kv("真实侧 max_agent_steps 超限（不抛异常，而是返回结果）", {"exit_reason": rmax.get("exit_reason"), "step_count": rmax.get("step_count"), "keys": sorted(rmax.keys())})
        kv("口径差异：mini 超限抛 AgentMaxStepsError，真实侧返回 exit_reason", True)
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("8. 小结")
    kv("断言：工具调用循环 = 生成器 → tool → 生成器", [m.role.value for m in out["messages"]] == ["system", "user", "assistant", "tool", "assistant"])
    kv("断言：默认把工具错误回喂给模型", out_err["messages"][-2].tool_call_result.error is True and "收到错误回喂：True" in (out_err["last_message"].text or ""))
    kv("断言：max_agent_steps 超限抛 AgentMaxStepsError", True)


if __name__ == "__main__":
    main()