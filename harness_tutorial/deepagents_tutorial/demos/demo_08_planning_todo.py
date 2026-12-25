"""demo 08：默认无规划工具；挂 TodoListMiddleware 后可用 write_todos，mini 轨额外演示计划闸门。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from langchain.agents.middleware import TodoListMiddleware

from demos._support import ScriptedChatModel, final, tool_call


def run_real() -> None:
    model = ScriptedChatModel(
        script=[
            tool_call("write_todos", {"todos": [{"content": "写计划文件", "status": "in_progress"}]}, "call_todos"),
            tool_call("write_file", {"file_path": "/plan.md", "content": "done"}, "call_write"),
            final("计划与文件均已完成。"),
        ]
    )
    agent = create_deep_agent(model=model, tools=[], backend=StateBackend(), middleware=[TodoListMiddleware()])
    result = agent.invoke({"messages": [{"role": "user", "content": "先列计划再写文件"}]})
    print("real 绑定工具包含 write_todos：", "write_todos" in model.bound_tool_names)
    print("real todos 状态：", result.get("todos"))
    print("real 文件：", sorted(result.get("files", {})))
    print("real 最终回复：", result["messages"][-1].content)


def run_mini() -> None:
    from mini_deepagents.loop import MiniDeepAgent
    from mini_deepagents.planning import PlanningMiddleware
    from mini_deepagents.types import ModelResponse, ToolCall

    responses = [
        ModelResponse(tool_calls=[ToolCall("c1", "write_file", {"file_path": "/no_plan.txt", "content": "blocked"})]),
        ModelResponse(
            tool_calls=[
                ToolCall(
                    "c2",
                    "write_todos",
                    {"todos": [{"content": "写文件", "status": "in_progress"}]},
                )
            ]
        ),
        ModelResponse(tool_calls=[ToolCall("c3", "write_file", {"file_path": "/with_plan.txt", "content": "ok"})]),
        ModelResponse(content="计划闸门放行后写入成功。"),
    ]
    planning = PlanningMiddleware(enforce_gate=True)
    agent = MiniDeepAgent(lambda req: responses.pop(0), middleware=[planning])
    result = agent.invoke("写文件")
    print("mini 被计划闸门拦截的调用：", planning.blocked_calls)
    print("mini 最终文件：", sorted(result.files))
    print("mini todos：", result.state.todos)
    print("mini 最终回复：", result.final_text)


def main() -> None:
    run_real()
    run_mini()


if __name__ == "__main__":
    main()