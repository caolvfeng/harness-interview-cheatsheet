"""demo 16：mock MCP 服务经 stdio JSON-RPC 接入真实 DeepAgents 工具列表。"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from langchain_core.tools import StructuredTool
from pydantic import create_model

from demos._support import ScriptedChatModel, final, last_tool_messages, tool_call
from mini_deepagents.mcp import MCPStdioClient

ROOT = Path(__file__).resolve().parent.parent


def build_langchain_tools(client: MCPStdioClient, server_name: str = "mock") -> list[StructuredTool]:
    tools: list[StructuredTool] = []
    for raw in client.list_tools():
        original = raw["name"]
        schema = raw.get("inputSchema", {})
        required = set(schema.get("required", []))
        fields: dict[str, Any] = {}
        for prop, spec in schema.get("properties", {}).items():
            prop_type = str if spec.get("type") == "string" else Any
            fields[prop] = (prop_type, ... if prop in required else None)
        args_model = create_model(f"{original}_args", **fields)

        def make_func(tool_name: str):
            def func(**kwargs: Any) -> str:
                return client.call_tool(tool_name, kwargs).content

            return func

        tools.append(
            StructuredTool.from_function(
                make_func(original),
                name=f"mcp__{server_name}__{original}",
                description=raw.get("description", ""),
                args_schema=args_model,
            )
        )
    return tools


def main() -> None:
    client = MCPStdioClient([sys.executable, str(ROOT / "examples" / "mcp_mock_server.py")])
    client.start()
    try:
        client.initialize()
        lc_tools = build_langchain_tools(client)
        print("MCP 工具列表：", [tool.name for tool in lc_tools])
        model = ScriptedChatModel(
            script=[
                tool_call("mcp__mock__weather_lookup", {"city": "深圳"}, "call_weather"),
                final("深圳天气已查询：晴，24C。"),
            ]
        )
        agent = create_deep_agent(model=model, tools=lc_tools, backend=StateBackend())
        result = agent.invoke({"messages": [{"role": "user", "content": "查一下深圳天气"}]})
        print("绑定工具包含 MCP 工具：", "mcp__mock__weather_lookup" in model.bound_tool_names)
        print("工具返回：", last_tool_messages(result)[0].content)
        print("最终回复：", result["messages"][-1].content)
    finally:
        client.close()


if __name__ == "__main__":
    main()