"""demo 11：RubricMiddleware 自评循环：needs_revision 注入反馈，修订后 satisfied。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.middleware.rubric import RubricMiddleware

from demos._support import ScriptedChatModel, final, tool_call


def grader_message(result: str, explanation: str, passed: bool, gap: str | None = None) -> object:
    criterion = {"name": "说明 Loop 由谁运行", "passed": passed}
    if not passed:
        criterion["gap"] = gap or "没有说明真实循环由 LangChain create_agent 与 LangGraph 提供"
    from langchain_core.messages import AIMessage

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "GraderResponse",
                "args": {"result": result, "explanation": explanation, "criteria": [criterion]},
                "id": f"grader_{result}",
                "type": "tool_call",
            }
        ],
    )


def main() -> None:
    evaluations: list[dict] = []
    model = ScriptedChatModel(
        script=[
            final("初稿：DeepAgents 自己写了一个 while 循环来实现 Agent Loop。"),
            grader_message("needs_revision", "需要说明真实循环来自 LangChain 与 LangGraph。", False),
            final("修订稿：DeepAgents 不自己实现循环，create_deep_agent 把中间件栈交给 LangChain create_agent，底层由 LangGraph 运行循环与检查点。"),
            grader_message("satisfied", "已准确说明循环来源。", True),
        ]
    )
    rubric_middleware = RubricMiddleware(model=model, max_iterations=2, on_evaluation=lambda item: evaluations.append(dict(item)))
    agent = create_deep_agent(model=model, tools=[], middleware=[rubric_middleware])
    result = agent.invoke(
        {
            "messages": [{"role": "user", "content": "解释 DeepAgents 的 Agent Loop 由谁实现"}],
            "rubric": "回答必须说明真实循环由 LangChain create_agent 与 LangGraph 提供，而不是 DeepAgents 自己写 while 循环。",
        }
    )
    print("模型调用次数：", len(model.requests))
    print("评估次数：", len(evaluations))
    print("评估结果：", [item.get("result") for item in evaluations])
    print("首次反馈：", evaluations[0].get("explanation"))
    print("最终回复：", result["messages"][-1].content)


if __name__ == "__main__":
    main()