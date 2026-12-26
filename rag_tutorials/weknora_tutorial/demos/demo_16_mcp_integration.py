# -*- coding: utf-8 -*-
"""第 16 章 MCP 接入 —— 内置 MCPServer 暴露知识库检索工具，MCPClient 完成
list_tools / call；演示未注册工具的边界错误。

真实锚点：
- 内置 MCP 服务端身份与限流前缀：``internal/mcpserver/server.go#L32-L38``；
- 单实例 + 工具过滤器 + 调用中间件：``internal/mcpserver/server.go#L108-L122``；
- 内置工具目录 12 个：``internal/mcpserver/server.go#L207-L222``；
- 出向工具名分组：``internal/types/mcp_endpoint_tools.go#L11-L34``；
- stdio 传输被安全禁用：``internal/mcp/manager.go#L175-L183``。
mini 模块：mini_weknora/agent.py（MCPServer/MCPClient）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import MCPClient, MCPServer, Tool, NotFoundError


def main() -> None:
    fx = S.build_fixture()

    def kb_search(query: str) -> str:
        hits = fx.index.search_keyword(query, top_k=2)
        return "；".join(h["text"].splitlines()[0] for h in hits)

    print(S.section("16.1 内置 MCP 服务端登记知识库工具"))
    server = MCPServer("policy-kb-mcp")
    server.register_tool(Tool("kb_search", "检索制度知识库",
                             {"properties": {"query": {"type": "string"}}, "required": ["query"]},
                             kb_search))

    def list_docs() -> str:
        return "；".join(S.corpus_names())

    server.register_tool(Tool("list_docs", "列出已入库制度文档",
                              {"properties": {}, "required": []}, list_docs))
    client = MCPClient(server)
    tool_specs = sorted(t["name"] for t in client.list_tools())
    print(S.kv("tools", tool_specs))

    print(S.section("16.2 客户端调用工具（call）"))
    reply = client.call("kb_search", {"query": "审批权限"})
    print(S.kv("reply", reply))
    docs_reply = client.call("list_docs", {})
    print(S.kv("docs_reply", docs_reply))

    print(S.section("16.3 边界：未注册工具返回 NotFoundError"))
    try:
        client.call("nonexistent_tool", {"query": "x"})
    except NotFoundError as exc:
        print(S.kv("error", {"type": type(exc).__name__, "message": str(exc)}))

    print(S.section("16.4 工具声明边界（只读优先口径，对应真实端点默认只开放只读工具）"))
    print(S.kv("endpoint_default", "新端点默认只开放只读工具；写工具需显式授权（真实侧见 mcp_endpoint_tools.go#L80-L90）"))
    print(S.kv("note", "mini MCP 为内存占位，不走真实 JSON-RPC；工具参数校验由调用方在 Agent 层完成"))


if __name__ == "__main__":
    main()
