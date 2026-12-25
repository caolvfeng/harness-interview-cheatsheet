"""demo 05：FilesystemPermission 的 deny 与 allow，权限在工具层生效。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import StateBackend

from demos._support import ScriptedChatModel, final, last_tool_messages, tool_call


def main() -> None:
    model = ScriptedChatModel(
        script=[
            tool_call("write_file", {"file_path": "/secrets/token.txt", "content": "top-secret"}, "call_denied"),
            tool_call("write_file", {"file_path": "/notes/ok.md", "content": "allowed"}, "call_allowed"),
            final("敏感文件被拒绝，普通笔记写入成功。"),
        ]
    )
    agent = create_deep_agent(
        model=model,
        tools=[],
        backend=StateBackend(),
        permissions=[FilesystemPermission(operations=["write"], paths=["/secrets/**"], mode="deny")],
    )
    result = agent.invoke({"messages": [{"role": "user", "content": "写两个文件"}]})
    for message in last_tool_messages(result):
        print(f"tool={message.name} status={message.status} content={str(message.content)[:70]!r}")
    print("实际存在文件：", sorted(result.get("files", {})))
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()