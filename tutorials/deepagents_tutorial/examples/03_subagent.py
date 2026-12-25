"""示例 3：用内置 task 工具委派子智能体，观察“上下文隔离 + 结果回传”。

主智能体不直接读取 /brief.md，而是把任务交给 general-purpose 子智能体；
子智能体在独立消息列表中 read_file，最后只把结论文本作为 task 的 ToolMessage 返回。
运行：
    python examples/03_subagent.py
"""

from __future__ import annotations

import os
from typing import Any, Iterator

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from deepagents import create_deep_agent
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
    call_count: int = 0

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
        self.call_count += 1
        # 第 1 次是主智能体，第 2、3 次是子智能体内循环，第 4 次回到主智能体
        print(f"[model call #{self.call_count}] 消息数={len(messages)}，首条类型={messages[0].type}")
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
                        "name": "task",
                        "args": {
                            "description": "读取 /brief.md，用一句话总结核心结论并返回。",
                            "subagent_type": "general-purpose",
                        },
                        "id": "call_task",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "read_file",
                        "args": {"file_path": "/brief.md"},
                        "id": "call_read",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="子智能体结论：DeepAgents 的 Harness 是中间件栈。"),
            AIMessage(content="已委派子智能体完成阅读，结论如上。"),
        ]
    )

    agent = create_deep_agent(model=model, tools=[], backend=StateBackend())
    result = agent.invoke(
        {
            "messages": [{"role": "user", "content": "总结 /brief.md"}],
            "files": {
                "/brief.md": {
                    "content": "DeepAgents 的 Harness 是中间件栈。\n",
                    "created_at": "2026-12-23T00:00:00Z",
                    "modified_at": "2026-12-23T00:00:00Z",
                }
            },
        }
    )

    for message in result["messages"]:
        if isinstance(message, ToolMessage):
            print(f"[tool:{message.name}] content={message.content!r}")
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()