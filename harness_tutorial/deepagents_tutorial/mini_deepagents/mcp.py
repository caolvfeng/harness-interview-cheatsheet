"""MCP stdio 客户端与工具适配（教学版）。"""

from __future__ import annotations

import json
import queue
import subprocess
import threading
from dataclasses import dataclass
from typing import Any, Callable

from .types import ToolResult
from .tools import ToolSpec


class MCPError(RuntimeError):
    pass


class MCPStdioClient:
    """最小 JSON-RPC 2.0 客户端：按行分帧，后台线程读取响应。"""

    def __init__(self, argv: list[str], timeout: float = 10.0) -> None:
        self.argv = argv
        self.timeout = timeout
        self._proc: subprocess.Popen[str] | None = None
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._next_id = 1
        self._pending: dict[int, dict[str, Any]] = {}

    def start(self) -> None:
        self._proc = subprocess.Popen(
            self.argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        assert self._proc and self._proc.stdout
        for line in self._proc.stdout:
            self._queue.put(line)
        self._queue.put(None)

    def _send(self, payload: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise MCPError("client not started")
        self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

    def _drain(self) -> None:
        while True:
            try:
                line = self._queue.get_nowait()
            except queue.Empty:
                return
            if line is None:
                continue
            message = json.loads(line)
            if "id" in message:
                self._pending[message["id"]] = message

    def request(self, method: str, params: dict[str, Any] | None = None, timeout: float | None = None) -> Any:
        request_id = self._next_id
        self._next_id += 1
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}})
        import time

        deadline = time.monotonic() + (timeout if timeout is not None else self.timeout)
        while request_id not in self._pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"MCP request timeout: {method}")
            try:
                line = self._queue.get(timeout=remaining)
            except queue.Empty as exc:
                raise TimeoutError(f"MCP request timeout: {method}") from exc
            if line is None:
                raise MCPError("MCP server closed stdout")
            message = json.loads(line)
            if "id" in message:
                self._pending[message["id"]] = message
        response = self._pending.pop(request_id)
        if "error" in response:
            raise MCPError(str(response["error"]))
        return response.get("result", {})

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def initialize(self) -> dict[str, Any]:
        result = self.request(
            "initialize",
            {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "mini_deepagents", "version": "0.1"}},
        )
        self.notify("notifications/initialized")
        return result

    def list_tools(self) -> list[dict[str, Any]]:
        return self.request("tools/list", {}).get("tools", [])

    def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        content = result.get("content", [])
        text = "\n".join(str(block.get("text", "")) for block in content if isinstance(block, dict))
        return ToolResult(content=text, is_error=bool(result.get("isError", False)))

    def close(self) -> None:
        if self._proc is not None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()
            except Exception:
                pass
            self._proc.terminate()
            try:
                self._proc.wait(timeout=3)
            except Exception:
                self._proc.kill()
            self._proc = None


@dataclass
class MCPToolAdapter:
    client: MCPStdioClient
    server_name: str = "mock"

    def _name(self, tool_name: str) -> str:
        return f"mcp__{self.server_name}__{tool_name}"

    def tool_specs(self) -> list[ToolSpec]:
        specs: list[ToolSpec] = []
        for raw in self.client.list_tools():
            original = raw["name"]
            full_name = self._name(original)

            def make_func(name: str = original) -> Callable[[dict[str, Any]], ToolResult]:
                def func(args: dict[str, Any]) -> ToolResult:
                    return self.client.call_tool(name, args)

                return func

            specs.append(
                ToolSpec(
                    full_name,
                    raw.get("description", ""),
                    raw.get("inputSchema", {"type": "object", "properties": {}}),
                    make_func(),
                )
            )
        return specs