#!/usr/bin/env python3
"""demo_17 MCP 会话池：复用引用计数、TTL 淘汰、工具路由注册与慢工具超时。

MCPSessionPool 按 server 复用客户端会话：acquire 累加 refcount、release 递减；
空闲会话超过 ttl_ticks 被淘汰后再次 acquire 触发重建；register_into 把远端工具
路由进本地 ToolRegistry；慢工具在 timeout 不足时得到 mcp_timeout（retryable），
放宽超时后成功返回。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.mcp import MCPSessionPool, MCPTimeoutError, build_notes_server
from mini_deerflow.tools import ToolRegistry


def main() -> None:
    pool = MCPSessionPool(max_sessions=2, ttl_ticks=2)
    pool.register_server("notes", build_notes_server)

    stage("1. 同一会话 acquire 两次：reused，refcount=2；release 两次归零")
    pool.acquire("notes")
    pool.acquire("notes")
    pool.release("notes")
    pool.release("notes")

    stage("2. register_into 把 notes 工具注册进本地注册表")
    registry = ToolRegistry()
    registered_tools = pool.register_into("notes", registry)

    stage("3. tick 推进时钟，空闲会话被 TTL 淘汰；再次 acquire 重建")
    pool.tick(3)
    pool.acquire("notes")

    stage("4. 慢工具：timeout=0.5 触发 mcp_timeout；timeout=5 成功")
    session = pool.acquire("notes")
    timeout_result = None
    try:
        session.client.call_tool("slow_task", {}, timeout=0.5)
    except MCPTimeoutError as exc:
        timeout_result = {"code": "mcp_timeout", "message": str(exc), "retryable": True}
    slow_ok = session.client.call_tool("slow_task", {}, timeout=5)
    pool.release("notes")

    stats = pool.stats()
    finish(
        "demo_17_mcp_session_pool",
        {
            "events": stats["events"],
            "final_sessions": stats["sessions"],
            "registered_tools": registered_tools,
            "timeout_result": timeout_result,
            "slow_ok": slow_ok,
        },
    )


if __name__ == "__main__":
    main()
