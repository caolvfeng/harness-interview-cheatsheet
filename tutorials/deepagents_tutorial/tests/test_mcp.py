from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mini_deepagents.mcp import MCPError, MCPStdioClient, MCPToolAdapter

ROOT = Path(__file__).resolve().parent.parent
MOCK_SERVER = ROOT / "examples" / "mcp_mock_server.py"


@pytest.fixture(scope="module")
def client():
    client = MCPStdioClient([sys.executable, str(MOCK_SERVER)])
    client.start()
    client.initialize()
    yield client
    client.close()


def test_mcp_initialize_and_list_tools(client):
    tools = client.list_tools()
    names = {tool["name"] for tool in tools}
    assert names == {"weather_lookup", "reverse_text"}
    weather = next(tool for tool in tools if tool["name"] == "weather_lookup")
    assert "city" in weather["inputSchema"]["properties"]


def test_mcp_call_weather(client):
    result = client.call_tool("weather_lookup", {"city": "深圳"})
    assert result.is_error is False
    assert "深圳" in result.content and "晴" in result.content


def test_mcp_call_reverse(client):
    result = client.call_tool("reverse_text", {"text": "deepagents"})
    assert result.content == "stnegapeed"


def test_mcp_call_unknown_tool_returns_error(client):
    with pytest.raises(MCPError) as exc:
        client.call_tool("nope", {})
    assert "unknown tool" in str(exc.value)


def test_mcp_adapter_specs(client):
    adapter = MCPToolAdapter(client, server_name="mock")
    specs = adapter.tool_specs()
    names = [spec.name for spec in specs]
    assert names == ["mcp__mock__weather_lookup", "mcp__mock__reverse_text"]
    weather = specs[0]
    assert weather.func({"city": "北京"}).content.startswith("北京")
    reverse = specs[1]
    assert reverse.func({"text": "abc"}).content == "cba"


def test_mcp_not_started_raises():
    client = MCPStdioClient([sys.executable, str(MOCK_SERVER)])
    with pytest.raises(MCPError):
        client.request("tools/list")
    client.close()