"""示例 2：FilesystemPermission 拦截越权写入，验证“工具层权限”而非提示词约束。

模型先尝试写 /secrets/token.txt，再尝试写 /notes/ok.md，最后总结。
运行：
    python examples/02_permissions.py
"""

from __future__ import annotations

import os
from typing import Any, Iterator

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import StateBackend
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from pydantic import Field


class ScriptedModel(BaseChatModel):
    script: list[AIMessage] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted-model"

    def bind_tools(self, tools: list[dict[str, Any] | type | BaseTool | Any], **kwargs: Any) -> Runnable:
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        msg = self._generate(messages, stop=stop, run_manager=run_manager, **kwargs).generations[0].message
        yield ChatGenerationChunk(
            message=AIMessageChunk(
                content=msg.content if isinstance(msg.content, str) else "",
                tool_calls=getattr(msg, "tool_calls", []),
                chunk_position="last",
            )
        )


def main() -> None:
    model = ScriptedModel(
        script=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "write_file",
                        "args": {"file_path": "/secrets/token.txt", "content": "top-secret"},
                        "id": "call_denied",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "write_file",
                        "args": {"file_path": "/notes/ok.md", "content": "allowed"},
                        "id": "call_allowed",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="敏感文件被拒绝写入，普通笔记写入成功。"),
        ]
    )

    agent = create_deep_agent(
        model=model,
        tools=[],
        backend=StateBackend(),
        permissions=[
            FilesystemPermission(operations=["write"], paths=["/secrets/**"], mode="deny"),
        ],
    )

    result = agent.invoke({"messages": [{"role": "user", "content": "写两个文件"}]})
    for message in result["messages"]:
        if isinstance(message, ToolMessage):
            print(f"[tool:{message.name}] status={message.status} content={message.content!r}")
    print("最终回复：", result["messages"][-1].content)
    print("实际落盘（StateBackend）：", sorted(result.get("files", {})))


if __name__ == "__main__":
    main()