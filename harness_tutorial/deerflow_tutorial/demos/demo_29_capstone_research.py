"""demo_29 综合案例：一次可恢复的深度研究（检索 → 写产物 → 最终回答）。

要点：
- 沙箱 uploads 预置 source.txt；注册 fake web_search 与 write_file 工具。
- 模型脚本 3 回合：web_search → write_file(outputs/research.md) → 最终回答。
- RunManager.run_sync + StreamBridge + WorkspaceChangeRecorder + MemoryManager 预置偏好。
- 记录 run 状态、事件类型、产物内容、ledger、usage、checkpoint、装配工具与激活技能。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import (
    AIMessage,
    LocalVirtualSandboxProvider,
    MemoryManager,
    RunManager,
    RunStatus,
    ScriptedChatModel,
    StreamBridge,
    Tool,
    ToolRegistry,
    WorkspaceChangeRecorder,
    build_lead_agent,
    seed_default_skills,
)


def main() -> None:
    stage("预置沙箱 uploads 与记忆偏好")
    provider = LocalVirtualSandboxProvider(seed=seed_default_skills)
    lease = provider.acquire("thread-29")
    sandbox = lease.sandbox
    sandbox.write_file(
        "/mnt/user-data/uploads/source.txt",
        "来源：成本工程部内部流程；BOM 测算、供应商报价分析、线束选型。\n",
    )

    registry = ToolRegistry()

    def web_search(args: dict, ctx) -> str:
        return "资料1：成本 Agent 三阶段落地（BOM 测算→报价分析→预测）。\n资料2：私有化部署要求内网隔离。"

    registry.register(
        Tool(
            name="web_search",
            description="检索内部成本资料",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
            handler=web_search,
            source="configured",
        )
    )

    def write_file(args: dict, ctx) -> str:
        ctx.sandbox.write_file(args["path"], args["content"])
        return f"已写入 {args['path']}"

    registry.register(
        Tool(
            name="write_file",
            description="把研究结论写入 outputs 目录",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"],
                "additionalProperties": False,
            },
            handler=write_file,
            source="configured",
        )
    )

    mem = MemoryManager()
    mem.remember("user-a", "我偏好先看证据再下结论", tags=["preference"])

    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [{"id": "tc-1", "name": "web_search", "args": {"query": "成本 Agent 落地"}}],
            },
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "tc-2",
                        "name": "write_file",
                        "args": {
                            "path": "/mnt/user-data/outputs/research.md",
                            "content": "# 成本 Agent 落地研究\n\n## 结论\n分三阶段落地。\n## 证据\n内部 BOM 测算与报价分析流程。\n## 待核验\n供应商报价数据口径。\n",
                        },
                    }
                ],
            },
            AIMessage(content="研究完成：结论已写入 outputs/research.md。"),
        ],
        name="scripted-29",
    )
    agent = build_lead_agent(model=model, registry=registry, memory=mem, sandbox_provider=provider)

    stage("RunManager 执行研究 run，事件接入 StreamBridge")
    manager = RunManager()
    bridge = StreamBridge(manager)
    recorder = WorkspaceChangeRecorder()
    recorder.begin("thread-29", sandbox)
    captured: dict[str, object] = {}

    def runner(ctx) -> dict[str, object]:
        result = agent.run(
            "thread-29",
            "/research-brief 研究成本 Agent 落地",
            run_id=ctx.run_id,
            user_id="user-a",
            event_sink=lambda et, data, ns="root": ctx.emit(et, data, namespace=ns),
        )
        captured["result"] = result
        return {"status": RunStatus.COMPLETED, "output": result.output, "checkpoint_id": result.checkpoint_id}

    record = manager.run_sync("thread-29", "/research-brief 研究成本 Agent 落地", runner)
    result = captured["result"]
    bridge.publish_values(record.run_id, {"stage": "research-done"}, namespace="root")

    event_types = [e.type for e in manager.events(record.run_id)]
    artifact_path = "/mnt/user-data/outputs/research.md"
    artifact_content = sandbox.read_file(artifact_path)

    ledger = recorder.finish(sandbox)
    assembly = agent.assembly(sandbox=sandbox)

    finish(
        "demo_29_capstone_research",
        {
            "run": {"status": record.status, "input": record.input, "output": record.output},
            "event_types": event_types,
            "artifact_path": artifact_path,
            "artifact_content": artifact_content,
            "ledger_summary": ledger.to_dict()["summary"],
            "ledger_fingerprint": ledger.fingerprint,
            "usage": result.usage,
            "checkpoint_id": result.checkpoint_id,
            "assembly_tools": [t["name"] for t in assembly.tools],
            "active_skills": assembly.skills,
        },
    )


if __name__ == "__main__":
    main()
