"""MCP 协议：JSON-RPC 帧、工具适配、会话池复用/淘汰与路由。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.mcp import (  # noqa: E402
    FakeMCPServer,
    FakeStdioTransport,
    MCPClient,
    MCPError,
    MCPProtocolError,
    MCPSessionPool,
    MCPToolAdapter,
    build_notes_server,
)
from mini_deerflow.tools import ToolError, ToolRegistry  # noqa: E402


def _notes_server_with_failing() -> FakeMCPServer:
    server = build_notes_server()

    def boom(args: dict) -> str:
        raise ValueError("boom-handler")

    server.add_tool("notes_boom", "必然失败的工具", {"type": "object"}, boom)
    return server


class TestMCPProtocol(unittest.TestCase):
    def test_initialize_reports_server_info(self):
        client = MCPClient(FakeStdioTransport(build_notes_server()))
        info = client.initialize()
        self.assertEqual(info["serverInfo"]["name"], "notes")
        self.assertIn("tools", info["capabilities"])
        self.assertEqual(info["protocolVersion"], "2024-11-05")

    def test_list_before_initialize_and_tool_call_success(self):
        raw = MCPClient(FakeStdioTransport(build_notes_server()))
        with self.assertRaises(MCPProtocolError):
            raw.list_tools()

        client = MCPClient(FakeStdioTransport(_notes_server_with_failing()))
        client.initialize()
        defs = client.list_tools()
        self.assertIn("notes_search", [t["name"] for t in defs])
        client.call_tool("notes_add", {"title": "t1", "text": "alpha"})
        result = client.call_tool("notes_search", {"query": "alpha"})
        self.assertFalse(result["isError"])
        self.assertIn("alpha", result["content"][0]["text"])

    def test_unknown_tool_error_and_business_is_error(self):
        client = MCPClient(FakeStdioTransport(_notes_server_with_failing()))
        client.initialize()
        with self.assertRaises(MCPError) as ctx:
            client.call_tool("no_such_tool", {})
        self.assertEqual(ctx.exception.code, -32602)
        result = client.call_tool("notes_boom", {})
        self.assertTrue(result["isError"])
        self.assertIn("boom-handler", result["content"][0]["text"])

    def test_notification_no_response_and_invalid_jsonrpc(self):
        server = build_notes_server()
        transport = FakeStdioTransport(server)
        client = MCPClient(transport)
        client.initialize()
        before = len(transport.server_to_client)
        notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self.assertIsNone(transport.exchange(notification))
        self.assertEqual(len(transport.server_to_client), before)

        bad = {"id": 1, "method": "tools/list"}
        self.assertEqual(transport.server.handle(bad)["error"]["code"], -32600)


class TestMCPToolAdapter(unittest.TestCase):
    def test_adapter_name_success_and_timeout(self):
        client = MCPClient(FakeStdioTransport(_notes_server_with_failing()))
        client.initialize()
        defs = client.list_tools()
        search_def = next(d for d in defs if d["name"] == "notes_search")
        adapter = MCPToolAdapter("notes", client, search_def)
        self.assertEqual(adapter.qualified_name, "mcp__notes__notes_search")
        tool = adapter.to_tool()
        self.assertEqual(tool.source, "mcp")
        client.call_tool("notes_add", {"title": "todo", "text": "milk"})
        self.assertIn("milk", tool.handler({"query": "milk"}, None))

        slow_def = next(d for d in defs if d["name"] == "slow_task")
        slow_adapter = MCPToolAdapter("notes", client, slow_def, timeout=0.05)
        with self.assertRaises(ToolError) as ctx:
            slow_adapter.to_tool().handler({}, None)
        self.assertEqual(ctx.exception.code, "mcp_timeout")
        self.assertTrue(ctx.exception.retryable)


class TestMCPSessionPool(unittest.TestCase):
    def test_acquire_reuse_release_refcount(self):
        pool = MCPSessionPool(max_sessions=4)
        pool.register_server("notes", build_notes_server)
        s1 = pool.acquire("notes")
        s2 = pool.acquire("notes")
        self.assertIs(s1, s2)
        self.assertEqual(s1.refcount, 2)
        pool.release("notes")
        self.assertEqual(pool._sessions["notes"].refcount, 1)
        pool.release("notes")
        self.assertEqual(pool._sessions["notes"].refcount, 0)

    def test_ttl_eviction_and_register_into(self):
        pool = MCPSessionPool(max_sessions=4, ttl_ticks=2)
        pool.register_server("notes", build_notes_server)
        pool.acquire("notes")
        pool.release("notes")
        pool.tick(3)
        self.assertNotIn("notes", pool._sessions)
        self.assertTrue(any(e["event"] == "evicted" for e in pool.events))

        registry = ToolRegistry()
        names = pool.register_into("notes", registry)
        self.assertIn("mcp__notes__notes_search", names)
        self.assertIn("mcp__notes__notes_add", registry.names())

    def test_max_sessions_lru_or_full_error(self):
        pool = MCPSessionPool(max_sessions=2)
        pool.register_server("a", build_notes_server)
        pool.register_server("b", build_notes_server)
        pool.register_server("c", build_notes_server)
        pool.acquire("a")
        pool.acquire("b")
        pool.release("a")
        pool.release("b")
        pool.acquire("c")
        self.assertEqual(len(pool._sessions), 2)
        self.assertTrue(any(e["event"] == "evicted_lru" for e in pool.events))

        full = MCPSessionPool(max_sessions=1)
        full.register_server("x", build_notes_server)
        full.register_server("y", build_notes_server)
        full.acquire("x")
        with self.assertRaises(MCPError):
            full.acquire("y")


if __name__ == "__main__":
    unittest.main()
