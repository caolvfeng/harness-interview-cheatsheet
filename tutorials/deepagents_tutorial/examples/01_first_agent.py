"""示例 1：用确定性模型离线跑通 create_deep_agent 的完整装配。

演示三件事：
1. 一行 create_deep_agent 装配了哪些内置中间件与工具；
2. 模型如何通过内置 write_file 工具写入虚拟文件系统；
3. StateBackend 把文件保存在图状态里，而不是本地磁盘。

运行（环境已有 deepagents==0.7.32 或 0.7.37）：
    python examples/01_first_agent.py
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
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from pydantic import Field


class ScriptedModel(BaseChatModel):
    """按剧本逐条返回 AIMessage 的假模型，用于离线验证 Harness 行为。"""

    script: list[AIMessage] = Field(default_factory=list)
    seen_tool_names: list[list[str]] = Field(default_factory=list)
    stream_delimiter: str | None = None

    @property
    def _llm_type(self) -> str:
        return "scripted-model"

    def bind_tools(
        self,
        tools: list[dict[str, Any] | type | BaseTool | Any],
        **kwargs: Any,
    ) -> Runnable:
        names = []
        for tool in tools:
            if isinstance(tool, dict):
                names.append(str(tool.get("name", "")))
            else:
                names.append(str(getattr(tool, "name", tool)))
        self.seen_tool_names.append(sorted(names))
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        if not self.script:
            raise RuntimeError("脚本已耗尽：请检查工具是否按预期回灌了 ToolMessage")
        message = self.script.pop(0)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        result = self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        message = result.generations[0].message
        content = message.content if isinstance(message.content, str) else ""
        # 非流式：整段内容与工具调用放在同一个 chunk
        yield ChatGenerationChunk(
            message=AIMessageChunk(
                content=content,
                tool_calls=getattr(message, "tool_calls", []),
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
                        "args": {
                            "file_path": "/report.md",
                            "content": "# 调研结论\n\nDeepAgents 用中间件栈装配 Harness。\n",
                        },
                        "id": "call_write_1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="已把结论写入 /report.md。"),
        ]
    )

    agent = create_deep_agent(
        model=model,
        tools=[],
        system_prompt="你是一个严谨的技术调研助手。",
        backend=StateBackend(),
        name="first-agent",
    )

    result = agent.invoke(
        {"messages": [{"role": "user", "content": "把调研结论写入 report.md"}]}
    )

    print("模型首次看到的工具：", model.seen_tool_names[0] if model.seen_tool_names else [])
    print("最终回复：", result["messages"][-1].content)
    files = result.get("files", {})
    print("StateBackend 中的文件：", sorted(files))
    for path, file_data in sorted(files.items()):
        print(f"--- {path} ---")
        print(file_data["content"].strip())


if __name__ == "__main__":
    main()