"""mini_haystack/agents.py —— Agent（工具调用循环的最小可用实现）。

对齐真实 haystack 3.6.0 ``haystack.components.agents.Agent`` 的外形与核心循环：
- ``Agent(chat_generator, tools=None, system_prompt=None, exit_conditions=None, max_agent_steps=100,
  raise_on_tool_invocation_failure=False)``；
- ``run(messages: list[ChatMessage])`` → ``{"messages": list[ChatMessage], "last_message": ChatMessage}``；
- 循环：调 chat_generator.run(messages=..., tools=tools) → 追加回复 → 若有 tool_calls 则逐个 Tool.invoke 并以
  ``ChatMessage.from_tool(tool_result, origin=tc, error=...)`` 追加 → 继续；回复无 tool_calls 且有文本时退出；
- 默认 ``exit_conditions=["text"]``；达到 ``max_agent_steps`` 抛 ``AgentMaxStepsError``；
- 工具调用失败：``raise_on_tool_invocation_failure=False`` 时把错误字符串作为 tool result 回喂给模型。

mini 的简化：不实现 state_schema、hooks（@hook）、user_prompt 模板、流式回调、breakpoints、continue_run；
工具直接按名字在 ``tools`` 列表里查找（不支持 Toolset 嵌套/搜索）。
"""
from __future__ import annotations

from typing import Any

from .component import component
from .datatypes import ChatMessage, ChatRole
from .errors import ComponentError
from .tools import Tool, ToolInvocationError, Toolset


class AgentMaxStepsError(ComponentError):
    pass


@component
class Agent:
    def __init__(
        self,
        chat_generator: Any,
        tools: list[Any] | None = None,
        system_prompt: str | None = None,
        exit_conditions: list[str] | None = None,
        max_agent_steps: int = 100,
        raise_on_tool_invocation_failure: bool = False,
    ) -> None:
        if chat_generator is None:
            raise ValueError("Agent requires a chat_generator.")
        if max_agent_steps <= 0:
            raise ValueError("max_agent_steps must be greater than 0.")
        self.chat_generator = chat_generator
        flat: list[Tool] = []
        for t in tools or []:
            if isinstance(t, Toolset):
                flat.extend(list(t))
            elif isinstance(t, Tool):
                flat.append(t)
            else:
                raise ValueError(f"Unsupported tool type: {type(t)}")
        names = [t.name for t in flat]
        if len(set(names)) != len(names):
            raise ComponentError("Tool names must be unique.")
        self.tools = flat
        self.system_prompt = system_prompt
        self.exit_conditions = exit_conditions if exit_conditions is not None else ["text"]
        self.max_agent_steps = max_agent_steps
        self.raise_on_tool_invocation_failure = raise_on_tool_invocation_failure

    def _tool_by_name(self, name: str) -> Tool | None:
        for t in self.tools:
            if t.name == name:
                return t
        return None

    @component.output_types(messages=list[ChatMessage], last_message=ChatMessage)
    def run(self, messages: list[ChatMessage]) -> dict[str, Any]:
        if not isinstance(messages, list):
            raise ValueError("Agent.run expects a list of ChatMessage objects.")
        msgs: list[ChatMessage] = list(messages)
        if self.system_prompt:
            msgs = [ChatMessage.from_system(self.system_prompt)] + msgs
        for _step in range(self.max_agent_steps):
            out = self.chat_generator.run(messages=msgs, tools=self.tools if self.tools else None)
            replies = out.get("replies") or []
            if not replies:
                raise ComponentError("chat_generator returned no replies.")
            reply: ChatMessage = replies[0]
            msgs.append(reply)
            if reply.tool_calls:
                for tc in reply.tool_calls:
                    tool = self._tool_by_name(tc.tool_name)
                    if tool is None:
                        err = ToolInvocationError(f"Tool '{tc.tool_name}' not found. Available: {[t.name for t in self.tools]}")
                        if self.raise_on_tool_invocation_failure:
                            raise err
                        msgs.append(ChatMessage.from_tool(tool_result=str(err), origin=tc, error=True))
                        continue
                    try:
                        result = tool.invoke(**tc.arguments)
                        msgs.append(ChatMessage.from_tool(tool_result=result, origin=tc, error=False))
                    except ToolInvocationError as e:
                        if self.raise_on_tool_invocation_failure:
                            raise
                        msgs.append(ChatMessage.from_tool(tool_result=str(e), origin=tc, error=True))
                continue
            if "text" in self.exit_conditions and reply.text:
                return {"messages": msgs, "last_message": reply}
            if not self.exit_conditions:
                return {"messages": msgs, "last_message": reply}
        raise AgentMaxStepsError(f"Agent reached the maximum number of steps ({self.max_agent_steps}) without exiting.")