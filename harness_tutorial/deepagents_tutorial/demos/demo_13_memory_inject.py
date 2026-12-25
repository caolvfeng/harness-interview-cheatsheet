"""demo 13：MemoryMiddleware 按顺序加载 AGENTS.md，剥离 HTML 注释后注入系统提示。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend

from demos._support import ScriptedChatModel, final, system_text_from_request

TS = "2026-01-01T00:00:00Z"


def main() -> None:
    model = ScriptedChatModel(script=[final("已读取项目记忆。")])
    agent = create_deep_agent(
        model=model,
        tools=[],
        backend=StateBackend(),
        memory=["/memory/global/AGENTS.md", "/memory/project/AGENTS.md"],
        system_prompt="你是一个遵守项目约定的助手。",
    )
    files = {
        "/memory/global/AGENTS.md": {
            "content": "全局约定：回答使用中文。\n<!-- 这条注释不能进入提示 -->\n",
            "created_at": TS,
            "modified_at": TS,
        },
        "/memory/project/AGENTS.md": {
            "content": "项目约定：先读 README，再修改代码。\n",
            "created_at": TS,
            "modified_at": TS,
        },
    }
    agent.invoke({"messages": [{"role": "user", "content": "打个招呼"}], "files": files})
    prompt = system_text_from_request(model.requests[0])
    print("包含全局记忆：", "全局约定：回答使用中文" in prompt)
    print("包含项目记忆：", "项目约定：先读 README" in prompt)
    print("HTML 注释被剥离：", "这条注释不能进入提示" not in prompt)
    print("记忆按来源顺序出现：", prompt.index("回答使用中文") < prompt.index("先读 README"))
    print("原有系统提示保留：", "你是一个遵守项目约定的助手" in prompt)
    print("最终回复：", "已读取项目记忆。")


if __name__ == "__main__":
    main()