"""demo 02：StateBackend 把文件保存在图状态里，而不是本地磁盘。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend

from demos._support import ScriptedChatModel, final, last_tool_messages, tool_call


def main() -> None:
    model = ScriptedChatModel(
        script=[
            tool_call("write_file", {"file_path": "/notes/plan.md", "content": "# Plan\n- step 1\n"}, "call_write"),
            tool_call("read_file", {"file_path": "/notes/plan.md"}, "call_read"),
            final("文件已写入并读回。"),
        ]
    )
    agent = create_deep_agent(model=model, tools=[], backend=StateBackend())
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "写一份计划并读回"}], "files": {"/seed.txt": {"content": "seed\n", "created_at": "2026-01-01T00:00:00Z", "modified_at": "2026-01-01T00:00:00Z"}}}
    )
    print("StateBackend 文件列表：", sorted(result.get("files", {})))
    print("plan.md 内容：", repr(result["files"]["/notes/plan.md"]["content"]))
    for message in last_tool_messages(result):
        print(f"工具结果 {message.name}: {str(message.content)[:80]!r}")
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()