"""9. 文件面：uploads 注入、artifacts 收集与线程输出目录。

先用 check_upload_path 校验安全名 / 路径穿越 / 绝对路径；再装配带 write_file 工具的
LeadAgent，让模型把报告写入 outputs 目录。展示 uploads 清单、artifacts 列表、
输出文件内容与 trace 中的 uploads 计数。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import (
    LeadAgent,
    LocalVirtualSandboxProvider,
    ScriptedChatModel,
    Tool,
    ToolRegistry,
    check_upload_path,
    seed_default_skills,
)


def main() -> None:
    stage("上传路径安全校验")
    path_checks: dict[str, dict] = {}
    for label, name in [
        ("safe", "invoice.pdf"),
        ("traversal", "../evil.txt"),
        ("absolute", "/etc/passwd"),
    ]:
        try:
            normalized = check_upload_path(name)
            path_checks[label] = {"accepted": True, "normalized": normalized}
        except ValueError as exc:
            path_checks[label] = {"accepted": False, "error": str(exc)}

    registry = ToolRegistry()

    def write_file(args: dict, ctx) -> str:
        return ctx.sandbox.write_file(args["path"], args["content"])

    registry.register(
        Tool(
            name="write_file",
            description="在线程 outputs 目录写入文件",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
            handler=write_file,
            source="builtin",
        )
    )

    def seed(sandbox) -> None:
        seed_default_skills(sandbox)
        sandbox.write_file("/mnt/user-data/uploads/invoice.pdf", "发票扫描件文本内容")

    provider = LocalVirtualSandboxProvider(seed=seed)
    lease = provider.acquire("t-uploads")  # 持有租约，run 释放后仍可读回文件

    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "call-1",
                        "name": "write_file",
                        "args": {
                            "path": "/mnt/user-data/outputs/report.md",
                            "content": "## 成本报告\n主材与加工费已核算完毕。",
                        },
                    }
                ],
            },
            {"content": "报告已写入 outputs 目录。"},
        ],
        name="scripted-upload",
    )

    agent = LeadAgent(model=model, registry=registry, sandbox_provider=provider)
    result = agent.run("t-uploads", "把成本报告写入 outputs", run_id="run-up-1")

    state = result.state
    upload_names = [u["name"] for u in state.get("uploads", [])]
    artifacts = state.get("artifacts", [])
    sandbox = provider.get("t-uploads")
    report_content = (
        sandbox.read_file("/mnt/user-data/outputs/report.md") if sandbox is not None else ""
    )
    upload_entry = next(
        (e for e in result.trace if e["middleware"] == "UploadsMiddleware"), None
    )

    finish(
        "demo_09_uploads_artifacts",
        {
            "upload_names": upload_names,
            "path_checks": path_checks,
            "artifacts": artifacts,
            "report_content": report_content,
            "trace_uploads_count": (upload_entry or {}).get("detail", {}).get("count"),
        },
    )


if __name__ == "__main__":
    main()
