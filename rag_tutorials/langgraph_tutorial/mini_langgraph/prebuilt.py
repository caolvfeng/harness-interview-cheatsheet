# -*- coding: utf-8 -*-
"""mini_langgraph.prebuilt —— 复刻 langgraph.prebuilt 的核心三件套：ToolNode / tools_condition / create_react_agent。

真实侧（langgraph/prebuilt/tool_node.py、chat_agent_executor.py）：
- ``ToolNode(tools, handle_tool_errors=True)``：读最后一条 AIMessage 的 ``tool_calls``，逐个执行工具，
  返回 ``{"messages": [ToolMessage(...)]}``；
- ``tools_condition(state)``：最后一条消息有 tool_calls → ``"tools"``，否则 ``END``；
- ``create_react_agent(model, tools, prompt=...)``：编译一个 agent ↔ tools 循环图（1.x 中已标记弃用，
  新项目用 langchain 的 create_agent，但本教程的演示仍以预置函数讲清「图 + 条件边」的本质）。
"""
from __future__ import annotations

import inspect
from typing import Any, Callable

from .graph import END, START, CompiledStateGraph, StateGraph
from .messages import AIMessage, AnyMessage, HumanMessage, MessagesState, SystemMessage, ToolMessage
from .tools import Tool, normalize_tools


class ToolNode:
    """离线工具执行节点（可作为 ``add_node("tools", ToolNode(...))`` 的节点函数）。"""

    def __init__(self, tools: list, *, handle_tool_errors: bool = True, name: str = "tools",
                 messages_key: str = "messages"):
        self.tools = normalize_tools(tools)
        self.handle_tool_errors = handle_tool_errors
        self.name = name
        self.messages_key = messages_key

    def invoke(self, state: dict) -> dict:
        messages = state.get(self.messages_key, [])
        if not messages:
            raise ValueError("ToolNode requires at least one message in state['messages'].")
        last = messages[-1]
        tool_calls = getattr(last, "tool_calls", None)
        if not tool_calls:
            raise ValueError(
                "ToolNode only accepts a message with tool_calls as the last message; got "
                f"{type(last).__name__} without tool_calls."
            )
        out: list[ToolMessage] = []
        for call in tool_calls:
            name = call.get("name")
            args = call.get("args") or {}
            call_id = call.get("id") or ""
            t = self.tools.get(name)
            if t is None:
                msg = f"Error: Tool '{name}' not found. Available tools: {sorted(self.tools)}"
                if not self.handle_tool_errors:
                    raise KeyError(msg)
                out.append(ToolMessage(content=msg, tool_call_id=call_id, name=str(name), status="error"))
                continue
            try:
                result = t.invoke(args)
                if inspect.isawaitable(result):  # pragma: no cover - 离线同步场景
                    raise TypeError("mini ToolNode does not support async tools.")
                out.append(ToolMessage(content=str(result), tool_call_id=call_id, name=name, status="success"))
            except Exception as exc:  # noqa: BLE001
                if not self.handle_tool_errors:
                    raise
                out.append(ToolMessage(content=f"Error: {type(exc).__name__}: {exc}", tool_call_id=call_id,
                                       name=str(name), status="error"))
        return {self.messages_key: out}

    def __call__(self, state: dict) -> dict:
        return self.invoke(state)


def tools_condition(state: dict, messages_key: str = "messages") -> str:
    """最后一条消息带 tool_calls → ``"tools"``；否则 ``"__end__"``。与真实一致。"""
    messages = state.get(messages_key) or []
    if not messages:
        return END
    last = messages[-1]
    if getattr(last, "tool_calls", None):
        return "tools"
    return END


class _ScriptedModelAdapter:
    """把「可调用对象 / 带 invoke 的对象」统一成可注入 system prompt 的模型。"""

    def __init__(self, model: Any, prompt: Any, tools: list):
        self.model = model
        self.prompt = prompt
        self.tools = tools

    def _prepare(self, messages: list) -> list:
        msgs = list(messages)
        if self.prompt is not None:
            text = self.prompt(messages) if callable(self.prompt) else str(self.prompt)
            msgs = [SystemMessage(content=text)] + msgs
        return msgs

    def __call__(self, messages: list) -> AIMessage:
        msgs = self._prepare(messages)
        if hasattr(self.model, "bind_tools"):
            bound = self.model.bind_tools(self.tools)
        else:
            bound = self.model
        if hasattr(bound, "invoke"):
            return bound.invoke(msgs)
        return bound(msgs)


def create_react_agent(model: Any, tools: list, *, prompt: Any = None, name: str | None = None,
                       checkpointer: Any = None, store: Any = None, handle_tool_errors: bool = True,
                       version: str = "v2", state_schema: Any = None, **kwargs) -> CompiledStateGraph:
    """构建并编译 ReAct agent 图：``START → agent →(tools_condition)→ tools → agent … → END``。

    - ``model``：可调用 ``model(messages) -> AIMessage``，或带 ``.invoke(messages)`` / ``.bind_tools(tools)`` 的对象；
    - ``prompt``：可选 system prompt 字符串或 ``prompt(messages) -> str`` 函数；
    - 返回 ``CompiledStateGraph``，输入输出都是 MessagesState 形状 ``{"messages": [...]}``。
    """
    schema = state_schema or MessagesState
    adapter = _ScriptedModelAdapter(model, prompt, tools)
    tool_node = ToolNode(tools, handle_tool_errors=handle_tool_errors)

    def call_model(state: dict) -> dict:
        response = adapter(state.get("messages", []))
        if not isinstance(response, AIMessage):
            raise TypeError(f"Model must return AIMessage, got {type(response).__name__}")
        return {"messages": [response]}

    builder = StateGraph(schema)
    builder.add_node("agent", call_model)
    builder.add_node("tools", tool_node)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition, ["tools", END])
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=checkpointer, store=store, name=name or "ReActAgent")


__all__ = ["ToolNode", "tools_condition", "create_react_agent"]