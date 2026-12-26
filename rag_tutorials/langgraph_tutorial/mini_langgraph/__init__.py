# -*- coding: utf-8 -*-
"""mini_langgraph —— 零第三方依赖的 LangGraph 教学内核（对照 langgraph 1.3.6 源码）。

模块地图（与真实 langgraph 包对照）：
    errors.py        ↔ langgraph/errors.py
    types.py         ↔ langgraph/types.py（Send / Command / Interrupt / interrupt / StateSnapshot / PregelTask）
    channels.py      ↔ langgraph/channels/*（LastValue / BinaryOperatorAggregate / Topic / EphemeralValue / AnyValue）
    messages.py      ↔ langchain_core.messages + langgraph/graph/message.py（消息协议 + add_messages）
    graph.py         ↔ langgraph/graph/state.py + langgraph/pregel/*（StateGraph / 超步调度 / 检查点 / 中断 / 流式）
    checkpointer.py  ↔ langgraph/checkpoint/memory/__init__.py（InMemorySaver）
    store.py         ↔ langgraph/store/memory/__init__.py（InMemoryStore）
    prebuilt.py      ↔ langgraph/prebuilt/*（ToolNode / tools_condition / create_react_agent）
    tools.py         ↔ langchain_core.tools 的 @tool / Tool 最小子集
    config.py        ↔ langgraph/config.py（get_stream_writer / get_config / Runtime）
"""
from .checkpointer import CheckpointTuple, InMemorySaver
from .channels import (
    MISSING, AnyValue, BaseChannel, BinaryOperatorAggregate, EphemeralValue, LastValue, Topic,
)
from .config import Runtime, get_config, get_store, get_stream_writer
from .errors import (
    EmptyChannelError, EmptyInputError, GraphInterrupt, GraphRecursionError, GraphValueError,
    InvalidUpdateError, LangGraphError,
)
from .graph import DEFAULT_RECURSION_LIMIT, CompiledStateGraph, GraphView, StateGraph, channels_from_schema
from .messages import (
    AIMessage, AnyMessage, BaseMessage, HumanMessage, MessagesState, RemoveMessage, SystemMessage,
    ToolMessage, add_messages, convert_to_message, convert_to_messages, message_to_dict, messages_to_dicts,
)
from .prebuilt import ToolNode, create_react_agent, tools_condition
from .store import InMemoryStore, SearchItem
from .tools import Tool, normalize_tools, tool, tool_to_openai_schema
from .types import (
    END, START, Command, Interrupt, PregelTask, RetryPolicy, Send, StateSnapshot, interrupt,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    # graph
    "StateGraph", "CompiledStateGraph", "GraphView", "START", "END", "DEFAULT_RECURSION_LIMIT",
    "channels_from_schema",
    # types
    "Send", "Command", "Interrupt", "interrupt", "StateSnapshot", "PregelTask", "RetryPolicy",
    # messages
    "BaseMessage", "HumanMessage", "AIMessage", "ToolMessage", "SystemMessage", "RemoveMessage",
    "MessagesState", "AnyMessage", "add_messages", "convert_to_message", "convert_to_messages",
    "message_to_dict", "messages_to_dicts",
    # channels
    "MISSING", "BaseChannel", "LastValue", "BinaryOperatorAggregate", "Topic", "EphemeralValue", "AnyValue",
    # persistence
    "InMemorySaver", "CheckpointTuple", "InMemoryStore", "SearchItem",
    # prebuilt / tools
    "ToolNode", "tools_condition", "create_react_agent", "Tool", "tool", "tool_to_openai_schema",
    "normalize_tools",
    # config
    "Runtime", "get_stream_writer", "get_config", "get_store",
    # errors
    "LangGraphError", "GraphRecursionError", "InvalidUpdateError", "EmptyChannelError",
    "EmptyInputError", "GraphValueError", "GraphInterrupt",
]