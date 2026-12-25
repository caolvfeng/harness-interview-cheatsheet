"""demo 06：低阈值触发摘要压缩，旧历史写入 /conversation_history/ 并保留摘要。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from deepagents.middleware.summarization import SummarizationMiddleware

from demos._support import ScriptedChatModel, final


def main() -> None:
    backend = StateBackend()
    model = ScriptedChatModel(
        script=[
            final("## SESSION INTENT\n压缩长对话\n## SUMMARY\n保留了目标与关键约束\n## ARTIFACTS\n无\n## NEXT STEPS\n继续回答"),
            final("摘要压缩完成，任务已收尾。"),
        ]
    )
    summarization = SummarizationMiddleware(
        model,
        backend=backend,
        trigger=("tokens", 60),
        keep=("messages", 1),
        trim_tokens_to_summarize=None,
    )
    agent = create_deep_agent(model=model, tools=[], backend=backend, middleware=[summarization])
    history = [
        {"role": "user", "content": "项目目标：把长对话压缩成可续接的摘要。"},
        {"role": "assistant", "content": "收到，会保留目标与约束。"},
        {"role": "user", "content": "约束：保留文件路径与下一步。" * 8},
        {"role": "assistant", "content": "已记录。"},
        {"role": "user", "content": "请继续完成收尾。"},
    ]
    result = agent.invoke({"messages": history})
    files = result.get("files", {})
    history_paths = sorted(path for path in files if path.startswith("/conversation_history/"))
    print("模型调用次数：", len(model.requests))
    print("历史文件：", history_paths)
    for path in history_paths:
        content = files[path]["content"] if isinstance(files[path], dict) else str(files[path])
        print("历史长度：", len(content), "包含原文：", "项目目标" in content)
    print("原始消息角色保持不变（非破坏式压缩）：", [message.type for message in result["messages"]])
    summary_in_request = any("SESSION INTENT" in message["content"] for message in model.requests[-1]["messages"])
    print("摘要进入下一次模型请求：", summary_in_request)
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()