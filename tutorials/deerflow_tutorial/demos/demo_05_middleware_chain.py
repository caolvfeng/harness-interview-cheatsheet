"""5. 中间件链：模型调用前到底发生了什么。

LeadAgent 装配 MemoryManager（预置 1 条偏好）、预置 uploads 文件与 echo 工具，
跑两个模型回合；从 trace 观察每轮中间件顺序与 detail 命中情况。
再追加一个自定义 Middleware 子类，重跑后确认其出现在 trace 中。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import (
    LeadAgent,
    LocalVirtualSandboxProvider,
    MemoryManager,
    Middleware,
    ScriptedChatModel,
    ToolRegistry,
    echo_tool,
    seed_default_skills,
)


class CustomTraceMiddleware(Middleware):
    name = "CustomTraceMiddleware"
    description = "教学用自定义中间件，验证可插拔顺序"

    def pre_model(self, session, state, payload) -> tuple[dict, dict]:
        return {}, {"marker": "seen"}


def main() -> None:
    memory = MemoryManager()
    memory.remember("user-1", "偏好使用中文回复并关注成本数据", tags=["preference"])

    registry = ToolRegistry()
    registry.register(echo_tool())

    def seed(sandbox) -> None:
        seed_default_skills(sandbox)
        sandbox.write_file("/mnt/user-data/uploads/notes.txt", "会议纪要草稿：成本口径待对齐")

    provider = LocalVirtualSandboxProvider(seed=seed)
    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {"id": "call-1", "name": "echo", "args": {"text": "成本口径"}}
                ],
            },
            {"content": "已结合记忆与上传文件给出结论。"},
        ],
        name="scripted-mw",
    )

    agent = LeadAgent(
        model=model,
        registry=registry,
        memory=memory,
        sandbox_provider=provider,
    )
    result = agent.run("t-middleware", "按我的偏好总结这份成本材料", run_id="run-mw-1")

    trace = result.trace
    first_middlewares = [entry["middleware"] for entry in trace if entry["iteration"] == 1]
    second_iteration_count = sum(1 for entry in trace if entry["iteration"] == 2)

    mem_entry = next((e for e in trace if e["middleware"] == "MemoryMiddleware"), None)
    upload_entry = next((e for e in trace if e["middleware"] == "UploadsMiddleware"), None)

    stage("追加自定义中间件后再跑一轮")
    agent.middlewares.append(CustomTraceMiddleware())
    result2 = agent.run("t-middleware-2", "再总结一次", run_id="run-mw-2")
    custom_seen = any(e["middleware"] == "CustomTraceMiddleware" for e in result2.trace)

    finish(
        "demo_05_middleware_chain",
        {
            "first_iteration_middlewares": first_middlewares,
            "second_iteration_count": second_iteration_count,
            "custom_middleware_seen": custom_seen,
            "memory_hits": (mem_entry or {}).get("detail", {}).get("hits"),
            "uploads_count": (upload_entry or {}).get("detail", {}).get("count"),
        },
    )


if __name__ == "__main__":
    main()
