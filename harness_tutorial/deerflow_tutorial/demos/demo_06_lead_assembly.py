"""6. Lead Agent 装配：assembly descriptor、签名哈希与延迟工具发现。

ToolRegistry 注册 echo / calculator 与一个 deferred 工具；先 acquire 沙箱使 skills
可发现，再 build_lead_agent。展示 assembly().to_dict()、descriptor_hash 两次一致、
registry.search("notes") 的延迟发现结果，以及 deferred 工具不在默认 schemas 中。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import (
    LocalVirtualSandboxProvider,
    ScriptedChatModel,
    Tool,
    ToolRegistry,
    build_lead_agent,
    calculator_tool,
    echo_tool,
    seed_default_skills,
)


def main() -> None:
    stage("注册内置工具与延迟工具")
    registry = ToolRegistry()
    registry.register(echo_tool())
    registry.register(calculator_tool())
    deferred = Tool(
        name="notes_search",
        description="在历史笔记中按关键词检索",
        deferred=True,
        tags=("notes", "history"),
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
        handler=lambda args, ctx: f"found: {args['query']}",
        source="mcp",
    )
    registry.register(deferred)

    stage("先 acquire 沙箱，使 skills 目录可被发现")
    provider = LocalVirtualSandboxProvider(seed=seed_default_skills)
    lease = provider.acquire("t-assembly")
    sandbox = lease.sandbox

    model = ScriptedChatModel(default_reply="装配演示", name="scripted-assembly")
    agent = build_lead_agent(model=model, registry=registry, sandbox_provider=provider)

    asm1 = agent.assembly(sandbox).to_dict()
    asm2 = agent.assembly(sandbox).to_dict()

    finish(
        "demo_06_lead_assembly",
        {
            "assembly": asm1,
            "hash_stable": asm1["descriptor_hash"] == asm2["descriptor_hash"],
            "deferred_search": registry.search("notes"),
            "default_tool_names": registry.names(include_deferred=False),
            "deferred_in_default_schemas": "notes_search"
            in registry.names(include_deferred=False),
        },
    )


if __name__ == "__main__":
    main()
