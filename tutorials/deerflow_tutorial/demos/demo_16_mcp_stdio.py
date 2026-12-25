#!/usr/bin/env python3
"""demo_16 MCP 协议：stdio JSON-RPC 帧、工具发现/调用、资源列表与注册表适配。

FakeStdioTransport 严格走一行一个 JSON-RPC 消息；MCPClient 完成 initialize 握手后
list_tools / tools/call / resources/list；MCPToolAdapter 把远端工具包装成 ToolRegistry
可注册的 mcp__<server>__<tool>；并演示未初始化调用与未知工具两条错误边界。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.mcp import (
    FakeStdioTransport,
    MCPClient,
    MCPError,
    MCPProtocolError,
    MCPToolAdapter,
    build_notes_server,
)
from mini_deerflow.tools import ToolRegistry


def main() -> None:
    stage("1. 构建 notes server 并完成 initialize 握手")
    server = build_notes_server()
    transport = FakeStdioTransport(server)
    client = MCPClient(transport)
    init_result = client.initialize()
    server_info = init_result["serverInfo"]

    stage("2. 工具发现 / 新增 / 检索 / 摘要 / 资源列表")
    tools = client.list_tools()
    add_result = client.call_tool("notes_add", {"title": "demo", "text": "MCP 笔记示例"})
    search_result = client.call_tool("notes_search", {"query": "demo"})
    summary_result = client.call_tool("notes_summary", {})
    resources = client.list_resources()

    stage("3. MCPToolAdapter 注册进 ToolRegistry 并经注册表调用")
    registry = ToolRegistry()
    for tool_def in tools:
        adapter = MCPToolAdapter("notes", client, tool_def)
        registry.register(adapter.to_tool(), replace=True)
    adapter_result = registry.invoke("mcp__notes__notes_search", {"query": "demo"})

    stage("4. 错误边界：未初始化客户端调用 list_tools")
    protocol_error = None
    try:
        fresh_client = MCPClient(FakeStdioTransport(build_notes_server()))
        fresh_client.list_tools()
    except MCPProtocolError as exc:
        protocol_error = {"code": exc.code, "message": str(exc)}

    stage("5. 错误边界：调用服务端不存在的工具（JSON-RPC error）")
    unknown_tool_error = None
    try:
        client.call_tool("no_such_tool", {})
    except MCPError as exc:
        unknown_tool_error = {"code": exc.code, "message": str(exc)}

    finish(
        "demo_16_mcp_stdio",
        {
            "server_info": server_info,
            "tools": [{"name": t["name"], "description": t["description"]} for t in tools],
            "add_result": add_result,
            "search_result": search_result,
            "summary_result": summary_result,
            "resources": resources,
            "adapter_result": adapter_result.to_dict(),
            "transport_counts": {
                "c2s": len(transport.client_to_server),
                "s2c": len(transport.server_to_client),
            },
            "protocol_error": protocol_error,
            "unknown_tool_error": unknown_tool_error,
        },
    )


if __name__ == "__main__":
    main()
