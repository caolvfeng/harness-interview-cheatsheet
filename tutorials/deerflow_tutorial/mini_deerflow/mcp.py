"""Fake stdio MCP：JSON-RPC 2.0 over 行分隔管道、工具适配与会话池。

真实 DeerFlow 的 mcp/ 使用官方 MCP 客户端 + stdio/HTTP 传输，mcp/session_pool.py 管理会话复用与租约。
这里不启动子进程，用内存双工管道严格走「一行一个 JSON-RPC 消息」的 stdio 帧格式。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .messages import estimate_tokens
from .tools import Tool, ToolError

PROTOCOL_VERSION = "2024-11-05"


class MCPError(RuntimeError):
    def __init__(self, code: int, message: str, *, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.data = data

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": str(self), "data": self.data}


class MCPTimeoutError(MCPError):
    def __init__(self, message: str = "MCP 请求超时") -> None:
        super().__init__(-32001, message)


class MCPProtocolError(MCPError):
    def __init__(self, message: str) -> None:
        super().__init__(-32600, message)


@dataclass
class MCPToolDef:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], Any]
    estimated_latency_s: float = 0.01


class FakeMCPServer:
    """最小 MCP server：initialize / tools/list / tools/call / resources/list。"""

    def __init__(self, name: str, *, version: str = "0.1.0") -> None:
        self.name = name
        self.version = version
        self.tools: dict[str, MCPToolDef] = {}
        self.resources: list[dict[str, str]] = []
        self.initialized = False
        self.call_count = 0
        self.trace: list[dict[str, Any]] = []

    def add_tool(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Callable[[dict[str, Any]], Any],
        *,
        latency_s: float = 0.01,
    ) -> None:
        self.tools[name] = MCPToolDef(name, description, input_schema, handler, latency_s)

    def _ok(self, req_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _err(self, req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            payload["data"] = data
        return {"jsonrpc": "2.0", "id": req_id, "error": payload}

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        self.trace.append({"method": message.get("method"), "id": message.get("id")})
        method = message.get("method")
        req_id = message.get("id")
        params = message.get("params") or {}
        if message.get("jsonrpc") != "2.0" or not isinstance(method, str):
            return self._err(req_id, -32600, "Invalid Request")
        if method == "notifications/initialized":
            return None
        if method == "initialize":
            self.initialized = True
            return self._ok(
                req_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}, "resources": {}},
                    "serverInfo": {"name": self.name, "version": self.version},
                },
            )
        if not self.initialized:
            return self._err(req_id, -32002, "Server not initialized")
        if method == "tools/list":
            return self._ok(
                req_id,
                {
                    "tools": [
                        {"name": t.name, "description": t.description, "inputSchema": t.input_schema}
                        for t in self.tools.values()
                    ]
                },
            )
        if method == "resources/list":
            return self._ok(req_id, {"resources": list(self.resources)})
        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if name not in self.tools:
                return self._err(req_id, -32602, f"Unknown tool: {name}")
            tool = self.tools[name]
            self.call_count += 1
            try:
                value = tool.handler(dict(arguments))
                text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
                return self._ok(req_id, {"content": [{"type": "text", "text": text}], "isError": False})
            except Exception as exc:
                return self._ok(
                    req_id,
                    {"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}], "isError": True},
                )
        return self._err(req_id, -32601, f"Method not found: {method}")


class FakeStdioTransport:
    """内存 stdio：客户端写入一行 JSON，服务端读取并回写一行 JSON。"""

    def __init__(self, server: FakeMCPServer) -> None:
        self.server = server
        self.client_to_server: list[str] = []
        self.server_to_client: list[str] = []
        self.closed = False

    def exchange(self, message: dict[str, Any], *, timeout: float = 5.0) -> dict[str, Any] | None:
        if self.closed:
            raise MCPError(-32000, "Transport closed")
        line_out = json.dumps(message, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.client_to_server.append(line_out)
        # 模拟延迟预算：慢工具在 timeout 不足时直接超时，而不是真的 sleep
        if message.get("method") == "tools/call":
            tool_name = (message.get("params") or {}).get("name")
            tool = self.server.tools.get(tool_name)
            if tool is not None and tool.estimated_latency_s > timeout:
                raise MCPTimeoutError(f"tools/call {tool_name} 需要 {tool.estimated_latency_s}s，超过 timeout={timeout}s")
        incoming = json.loads(line_out)  # 契约校验：必须可 JSON 往返
        response = self.server.handle(incoming)
        if response is None:
            return None
        line_in = json.dumps(response, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.server_to_client.append(line_in)
        return json.loads(line_in)


class MCPClient:
    def __init__(self, transport: FakeStdioTransport) -> None:
        self.transport = transport
        self._next_id = 0
        self.server_info: dict[str, Any] = {}
        self._initialized = False

    def _request(self, method: str, params: dict[str, Any] | None = None, *, timeout: float = 5.0) -> Any:
        self._next_id += 1
        message = {"jsonrpc": "2.0", "id": self._next_id, "method": method}
        if params is not None:
            message["params"] = params
        response = self.transport.exchange(message, timeout=timeout)
        if response is None:
            raise MCPProtocolError(f"{method} 未返回响应")
        if "error" in response:
            err = response["error"]
            raise MCPError(int(err.get("code", -32000)), str(err.get("message", "unknown")), data=err.get("data"))
        return response.get("result")

    def initialize(self) -> dict[str, Any]:
        result = self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "mini-deerflow", "version": "0.1.0"},
            },
        )
        self.server_info = result
        self._initialized = True
        notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self.transport.exchange(notification)
        return result

    def list_tools(self) -> list[dict[str, Any]]:
        if not self._initialized:
            raise MCPProtocolError("调用 tools/list 前必须先 initialize")
        return list(self._request("tools/list").get("tools") or [])

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None, *, timeout: float = 5.0) -> dict[str, Any]:
        if not self._initialized:
            raise MCPProtocolError("调用 tools/call 前必须先 initialize")
        return dict(self._request("tools/call", {"name": name, "arguments": arguments or {}}, timeout=timeout))

    def list_resources(self) -> list[dict[str, str]]:
        return list(self._request("resources/list").get("resources") or [])


class MCPToolAdapter:
    """把 MCP 工具包装成 ToolRegistry 可注册的 Tool（命名 mcp__<server>__<tool>）。"""

    def __init__(self, server_name: str, client: MCPClient, tool_def: dict[str, Any], *, timeout: float = 5.0) -> None:
        self.server_name = server_name
        self.client = client
        self.tool_name = tool_def["name"]
        self.timeout = timeout
        self.qualified_name = f"mcp__{server_name}__{self.tool_name}"
        self._tool_def = tool_def

    def to_tool(self) -> Tool:
        def _handler(args: dict[str, Any], ctx: Any) -> str:
            try:
                result = self.client.call_tool(self.tool_name, args, timeout=self.timeout)
            except MCPTimeoutError as exc:
                raise ToolError("mcp_timeout", str(exc), retryable=True) from exc
            except MCPError as exc:
                raise ToolError("mcp_error", str(exc), retryable=exc.code in (-32001, -32000), details=exc.to_dict()) from exc
            text = "\n".join(
                item.get("text", "")
                for item in result.get("content") or []
                if isinstance(item, dict) and item.get("type") == "text"
            )
            if result.get("isError"):
                raise ToolError("mcp_tool_error", text or "MCP tool returned isError=true", retryable=False)
            return text

        return Tool(
            name=self.qualified_name,
            description=f"[MCP:{self.server_name}] {self._tool_def.get('description', '')}",
            parameters=dict(self._tool_def.get("inputSchema") or {"type": "object", "properties": {}}),
            handler=_handler,
            source="mcp",
            tags=(self.server_name, "mcp"),
        )


@dataclass
class MCPSession:
    server: str
    client: MCPClient
    refcount: int = 1
    created_tick: int = 0
    last_used_tick: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "server": self.server,
            "refcount": self.refcount,
            "created_tick": self.created_tick,
            "last_used_tick": self.last_used_tick,
            "initialized": self.client._initialized,
        }


class MCPSessionPool:
    """按 server 复用客户端会话；支持引用计数、TTL 淘汰与工具路由。"""

    def __init__(self, *, max_sessions: int = 4, ttl_ticks: int = 3) -> None:
        self.max_sessions = max_sessions
        self.ttl_ticks = ttl_ticks
        self._servers: dict[str, FakeMCPServer] = {}
        self._factories: dict[str, Callable[[], FakeMCPServer]] = {}
        self._sessions: dict[str, MCPSession] = {}
        self.clock = 0
        self.events: list[dict[str, Any]] = []

    def register_server(self, name: str, server: FakeMCPServer | Callable[[], FakeMCPServer]) -> None:
        self._servers[name] = server if isinstance(server, FakeMCPServer) else server()
        self._factories[name] = (lambda s=self._servers[name]: s) if isinstance(server, FakeMCPServer) else server

    def tick(self, n: int = 1) -> int:
        self.clock += n
        self._evict_expired()
        return self.clock

    def _evict_expired(self) -> None:
        expired = [
            name for name, sess in self._sessions.items()
            if sess.refcount == 0 and self.clock - sess.last_used_tick > self.ttl_ticks
        ]
        for name in sorted(expired):
            del self._sessions[name]
            self.events.append({"tick": self.clock, "event": "evicted", "server": name})

    def acquire(self, server_name: str) -> MCPSession:
        if server_name not in self._servers:
            raise KeyError(f"MCP server 未配置：{server_name}")
        self._evict_expired()
        existing = self._sessions.get(server_name)
        if existing is not None:
            existing.refcount += 1
            existing.last_used_tick = self.clock
            self.events.append({"tick": self.clock, "event": "reused", "server": server_name, "refcount": existing.refcount})
            return existing
        if len(self._sessions) >= self.max_sessions:
            idle = [n for n, s in self._sessions.items() if s.refcount == 0]
            if not idle:
                raise MCPError(-32000, f"MCP 会话池已满：{len(self._sessions)}/{self.max_sessions}")
            victim = min(idle, key=lambda n: (self._sessions[n].last_used_tick, n))
            del self._sessions[victim]
            self.events.append({"tick": self.clock, "event": "evicted_lru", "server": victim})
        server = self._factories[server_name]()
        client = MCPClient(FakeStdioTransport(server))
        client.initialize()
        session = MCPSession(server=server_name, client=client, created_tick=self.clock, last_used_tick=self.clock)
        self._sessions[server_name] = session
        self.events.append({"tick": self.clock, "event": "created", "server": server_name})
        return session

    def release(self, server_name: str) -> None:
        sess = self._sessions.get(server_name)
        if sess is None:
            return
        sess.refcount = max(0, sess.refcount - 1)
        sess.last_used_tick = self.clock

    def list_server_tools(self, server_name: str) -> list[dict[str, Any]]:
        session = self.acquire(server_name)
        try:
            return session.client.list_tools()
        finally:
            self.release(server_name)

    def register_into(self, server_name: str, registry: Any, *, timeout: float = 5.0) -> list[str]:
        session = self.acquire(server_name)
        try:
            defs = session.client.list_tools()
            names: list[str] = []
            for tool_def in defs:
                adapter = MCPToolAdapter(server_name, session.client, tool_def, timeout=timeout)
                registry.register(adapter.to_tool(), replace=True)
                names.append(adapter.qualified_name)
            return sorted(names)
        finally:
            self.release(server_name)

    def stats(self) -> dict[str, Any]:
        return {
            "clock": self.clock,
            "sessions": [self._sessions[k].to_dict() for k in sorted(self._sessions)],
            "events": list(self.events),
        }


def build_notes_server() -> FakeMCPServer:
    """演示用 MCP server：带状态的内存笔记库。"""
    server = FakeMCPServer("notes", version="0.2.0")
    notes: list[dict[str, str]] = []

    def add(args: dict[str, Any]) -> str:
        note = {"title": str(args["title"]), "text": str(args["text"])}
        notes.append(note)
        return f"added:{len(notes)}:{note['title']}"

    def search(args: dict[str, Any]) -> str:
        query = str(args.get("query", "")).lower()
        hits = [n for n in notes if query in (n["title"] + " " + n["text"]).lower()]
        return json.dumps([{"title": n["title"], "text": n["text"]} for n in hits], ensure_ascii=False)

    def summary(args: dict[str, Any]) -> str:
        chars = sum(len(n["title"]) + len(n["text"]) for n in notes)
        return json.dumps({"count": len(notes), "chars": chars}, ensure_ascii=False)

    def slow(args: dict[str, Any]) -> str:
        return "slow-task-completed"

    server.add_tool(
        "notes_add",
        "新增一条笔记",
        {
            "type": "object",
            "properties": {"title": {"type": "string"}, "text": {"type": "string"}},
            "required": ["title", "text"],
            "additionalProperties": False,
        },
        add,
    )
    server.add_tool(
        "notes_search",
        "按关键词检索笔记",
        {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
        search,
        latency_s=0.2,
    )
    server.add_tool(
        "notes_summary",
        "返回笔记数量与字符数",
        {"type": "object", "properties": {}, "additionalProperties": False},
        summary,
        latency_s=0.05,
    )
    server.add_tool(
        "slow_task",
        "高延迟任务，用于验证超时与取消边界",
        {"type": "object", "properties": {}, "additionalProperties": False},
        slow,
        latency_s=2.0,
    )
    server.resources.append({"uri": "notes://all", "name": "all notes", "mimeType": "application/json"})
    return server