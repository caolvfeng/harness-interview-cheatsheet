"""Mock MCP stdio 服务：实现 initialize、tools/list、tools/call 三个方法。"""

from __future__ import annotations

import json
import sys

TOOLS = [
    {
        "name": "weather_lookup",
        "description": "查询城市天气（教学 mock）",
        "inputSchema": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
    {
        "name": "reverse_text",
        "description": "反转字符串（教学 mock）",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
]


def call_tool(name: str, args: dict) -> str:
    if name == "weather_lookup":
        city = args.get("city", "")
        return f"{city}: 晴 24C（mock 数据）"
    if name == "reverse_text":
        return str(args.get("text", ""))[::-1]
    raise ValueError(f"unknown tool {name}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        method = message.get("method")
        request_id = message.get("id")
        if request_id is None:
            continue
        try:
            if method == "initialize":
                result = {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "mock-mcp", "version": "0.1"},
                }
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                params = message.get("params", {})
                text = call_tool(params.get("name", ""), params.get("arguments", {}))
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            else:
                raise ValueError(f"unsupported method {method}")
            response = {"jsonrpc": "2.0", "id": request_id, "result": result}
        except Exception as exc:
            response = {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": str(exc)}}
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()