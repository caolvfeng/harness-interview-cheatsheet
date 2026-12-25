"""demo 07：大工具输出卸载为 artifact，只给模型返回头尾预览（mini 轨）。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deepagents.backend import MemoryBackend
from mini_deepagents.loop import MiniDeepAgent
from mini_deepagents.summarization import ToolOutputSlimMiddleware
from mini_deepagents.tools import ToolSpec
from mini_deepagents.types import ModelResponse, ToolCall, ToolResult, ToolMessage


def main() -> None:
    backend = MemoryBackend()
    slim = ToolOutputSlimMiddleware(backend, max_chars=120, preview_chars=40)
    big_text = "HEAD-" + ("0123456789" * 30) + "-TAIL"
    dump_tool = ToolSpec(
        "dump_report",
        "返回一份很长的报告",
        {"type": "object", "properties": {}},
        lambda args: ToolResult(content=big_text),
    )

    class ScriptModel:
        def __init__(self) -> None:
            self.calls = 0

        def __call__(self, request):
            self.calls += 1
            if self.calls == 1:
                return ModelResponse(tool_calls=[ToolCall("call_dump", "dump_report", {})])
            return ModelResponse(content="报告已生成并卸载。")

    agent = MiniDeepAgent(ScriptModel(), tools=[dump_tool], middleware=[slim], backend=backend)
    result = agent.invoke("生成报告")
    tool_message = next(m for m in result.messages if isinstance(m, ToolMessage))
    print("原始输出长度：", len(big_text))
    print("模型看到的输出：")
    print(tool_message.content)
    print("artifact 路径：", slim.offloaded_paths)
    print("artifact 原始长度：", len(backend.read(slim.offloaded_paths[0])))
    print("最终回复：", result.final_text)


if __name__ == "__main__":
    main()