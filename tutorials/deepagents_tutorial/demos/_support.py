"""真实 DeepAgents 示例共享：离线脚本化聊天模型与输出工具。"""

from __future__ import annotations

import os
from typing import Any, Iterator

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGCHAIN_TRACING"] = "false"

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from pydantic import Field


class ScriptedChatModel(BaseChatModel):
    """按脚本依次返回 AIMessage，不访问任何网络或真实模型。"""

    script: list[AIMessage] = Field(default_factory=list)
    requests: list[dict[str, Any]] = Field(default_factory=list)
    bound_tool_names: list[str] = Field(default_factory=list)
    label: str = "scripted"

    @property
    def _llm_type(self) -> str:
        return "scripted-chat-model"

    def bind_tools(self, tools: list[dict[str, Any] | type | BaseTool | Any], **kwargs: Any) -> Runnable:
        names: list[str] = []
        for tool in tools:
            if isinstance(tool, BaseTool):
                names.append(tool.name)
            elif isinstance(tool, dict):
                names.append(str(tool.get("name", tool.get("function", {}).get("name", "?"))))
            else:
                names.append(getattr(tool, "__name__", str(tool)))
        self.bound_tool_names = sorted(set(names))
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        snapshot = []
        for message in messages:
            content = message.content
            if not isinstance(content, str):
                content = str(content)
            snapshot.append({"type": message.type, "content": content, "tool_calls": getattr(message, "tool_calls", [])})
        self.requests.append(
            {
                "label": self.label,
                "messages": snapshot,
                "bound_tools": list(self.bound_tool_names),
                "remaining_script": len(self.script),
            }
        )
        if not self.script:
            raise RuntimeError("ScriptedChatModel 脚本已用完，但模型又被调用了一次")
        return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        msg = self._generate(messages, stop=stop, run_manager=run_manager, **kwargs).generations[0].message
        content = msg.content if isinstance(msg.content, str) else ""
        yield ChatGenerationChunk(
            message=AIMessageChunk(content=content, tool_calls=getattr(msg, "tool_calls", []), chunk_position="last")
        )


def tool_call(name: str, args: dict[str, Any], call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])


def final(text: str) -> AIMessage:
    return AIMessage(content=text)


def last_tool_messages(result: dict[str, Any]) -> list[Any]:
    messages = result.get("messages", [])
    return [m for m in messages if getattr(m, "type", None) == "tool"]


def system_text_from_request(request: dict[str, Any]) -> str:
    for message in request["messages"]:
        if message["type"] == "system":
            return message["content"]
    return ""