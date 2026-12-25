"""demo 12：Skills 多来源覆盖、目录渐进披露、read_file 加载全文与 pinned_skills。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend

from demos._support import ScriptedChatModel, final, last_tool_messages, system_text_from_request, tool_call

TS = "2026-01-01T00:00:00Z"


def file_entry(content: str) -> dict:
    return {"content": content, "created_at": TS, "modified_at": TS}


def main() -> None:
    files = {
        "/skills/user/notes/SKILL.md": file_entry(
            "---\nname: notes\ndescription: 用户版笔记技能\n---\n旧版步骤：直接总结。\n"
        ),
        "/skills/project/notes/SKILL.md": file_entry(
            "---\nname: notes\ndescription: 项目版笔记技能，覆盖用户版\n---\n步骤一：读取 /notes.md。\n步骤二：用三条要点总结。\n"
        ),
        "/skills/project/review/SKILL.md": file_entry(
            "---\nname: review\ndescription: 代码复核技能\n---\n检查错误处理、边界条件和测试覆盖。\n"
        ),
        "/notes.md": file_entry("- 中间件栈可替换\n- 子智能体上下文隔离\n- 摘要压缩非破坏\n"),
    }
    model = ScriptedChatModel(
        script=[
            tool_call("read_file", {"file_path": "/skills/project/notes/SKILL.md", "limit": 1000}, "call_read_skill"),
            final("已按照 notes 技能读取并总结。"),
        ]
    )
    agent = create_deep_agent(
        model=model,
        tools=[],
        backend=StateBackend(),
        skills=["/skills/user/", "/skills/project/"],
    )
    result = agent.invoke({"messages": [{"role": "user", "content": "按 notes 技能总结 /notes.md"}], "files": files})
    system_prompt = system_text_from_request(model.requests[0])
    print("目录包含 notes：", "notes" in system_prompt, "包含 review：", "review" in system_prompt)
    print("后来源覆盖前来源：", "项目版笔记技能" in system_prompt and "用户版笔记技能" not in system_prompt)
    print("目录阶段只给摘要，不含正文步骤：", "步骤一：读取" not in system_prompt)
    tool_message = last_tool_messages(result)[0]
    print("模型按需读到全文：", "步骤二：用三条要点总结" in str(tool_message.content))
    print("最终回复：", result["messages"][-1].content)

    pinned_model = ScriptedChatModel(script=[final("已按 pinned skill 执行。")])
    pinned_agent = create_deep_agent(
        model=pinned_model,
        tools=[],
        backend=StateBackend(),
        skills=["/skills/user/", "/skills/project/"],
    )
    pinned_agent.invoke(
        {
            "messages": [{"role": "user", "content": "按 notes 技能执行"}],
            "files": files,
            "pinned_skills": ["notes"],
        }
    )
    pinned_messages = pinned_model.requests[0]["messages"]
    print("pinned_skills 全文进入对话：", any('<skill name="notes"' in m["content"] for m in pinned_messages))


if __name__ == "__main__":
    main()