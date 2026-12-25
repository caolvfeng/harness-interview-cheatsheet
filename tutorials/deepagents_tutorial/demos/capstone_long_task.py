"""综合案例：离线长任务 Agent（mini 轨），串联记忆、技能、规划、权限、子智能体、卸载与自评。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deepagents.backend import MemoryBackend
from mini_deepagents.loop import MiniDeepAgent
from mini_deepagents.memory import MemoryMiddleware
from mini_deepagents.permissions import PermissionRule
from mini_deepagents.planning import PlanningMiddleware
from mini_deepagents.rubric import GraderVerdict, RubricMiddleware
from mini_deepagents.skills import SkillsMiddleware
from mini_deepagents.subagents import SubAgentMiddleware, SubAgentSpec
from mini_deepagents.summarization import ToolOutputSlimMiddleware
from mini_deepagents.types import ModelResponse, ToolCall

TS = "2026-01-01T00:00:00Z"


def main() -> None:
    backend = MemoryBackend(
        files={
            "/AGENTS.md": "# 项目记忆\n报告必须包含风险一节。\n<!-- 内部注释不注入 -->\n",
            "/skills/report/SKILL.md": "---\nname: report\ndescription: 调研报告写作技能\n---\n先读资料，再写结论与风险。\n",
            "/notes.md": "资料一：DeepAgents 使用中间件栈。\n资料二：摘要压缩把旧历史写入后端。\n资料三：计划闸门要求先 write_todos。\n",
        }
    )
    responses = [
        ModelResponse(tool_calls=[ToolCall("c1", "write_todos", {"todos": [{"content": "调研并写报告", "status": "in_progress"}]})]),
        ModelResponse(tool_calls=[ToolCall("c2", "write_file", {"file_path": "/secrets/leak.txt", "content": "secret"})]),
        ModelResponse(tool_calls=[ToolCall("c3", "task", {"description": "读取 /notes.md 并返回三条要点", "subagent_type": "researcher"})]),
        ModelResponse(tool_calls=[ToolCall("c4", "read_file", {"file_path": "/notes.md"})]),
        ModelResponse(content="子智能体要点：中间件栈、摘要卸载、计划闸门。"),
        ModelResponse(tool_calls=[ToolCall("c5", "write_file", {"file_path": "/report.md", "content": "# 报告\n三条要点已完成。\n"})]),
        ModelResponse(content="初稿：报告已写入 /report.md。"),
        ModelResponse(content="修订稿：报告已写入 /report.md，并补充风险：权限规则阻止敏感路径写入。"),
    ]

    def model(request) -> ModelResponse:
        return responses.pop(0)

    backend_for_slim = backend
    planning = PlanningMiddleware(enforce_gate=True)
    rubric = RubricMiddleware(
        rubric="最终回复必须包含风险一节",
        grader=lambda text, messages: GraderVerdict(
            "satisfied" if "风险" in messages[-1].content else "needs_revision",
            "" if "风险" in messages[-1].content else "缺少风险说明，请补充后重新答复",
        ),
        max_iterations=2,
    )
    parent = MiniDeepAgent(
        model=model,
        tools=[],
        middleware=[],
        backend=backend,
        permissions=[PermissionRule(operations=["write"], paths=["/secrets/**"], mode="deny")],
    )
    subagents = SubAgentMiddleware(
        parent,
        [SubAgentSpec(name="researcher", description="读取资料并返回要点", system_prompt="你是研究员，只返回三条要点。", mode="isolated")],
    )
    parent.middleware = [
        MemoryMiddleware(backend, ["/AGENTS.md"]),
        SkillsMiddleware(backend, ["/skills/"]),
        planning,
        subagents,
        ToolOutputSlimMiddleware(backend_for_slim, max_chars=200),
        rubric,
    ]
    result = parent.invoke("完成调研报告")
    files = result.files
    report = files.get("/report.md", "")
    print("状态：", result.status)
    print("todos：", result.state.todos)
    print("被计划闸门拦截次数：", len(planning.blocked_calls))
    print("敏感文件是否写入：", "/secrets/leak.txt" in files)
    print("子智能体运行：", [(run["name"], run["mode"], run["child_message_count"]) for run in subagents.runs])
    print("报告内容：", report.replace("\n", " | "))
    print("rubric 评估：", [(item["iteration"], item["verdict"]) for item in result.state.extra.get("rubric_history", [])])
    print("最终回复：", result.final_text)


if __name__ == "__main__":
    main()