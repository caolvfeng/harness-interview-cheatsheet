#!/usr/bin/env python3
"""demo_22_mcp_dynamic.py —— 第 22 章：MCP 动态接入与插件工具的注册表生命周期。

对应章节：第 22 章（MCP 动态接入与插件工具）。
真实源码：tools/mcp_tool_agent.py、tools/mcp_tool_discovery.py、tools/mcp_oauth.py、
tools/registry.py（register / discover_builtin_tools / check_fn 缓存）。
mini_hermes 模块：registry.py。
"""
from __future__ import annotations

import types

from _support import dumps, fresh_dir, kv, section

from mini_hermes.registry import MissingRegistrationError, ToolRegistry

work = fresh_dir("demo_22_mcp_dynamic")

section("1. discover：工具模块导入即注册，漏登记一个就被拦住")
reg = ToolRegistry()


def _register_ok(r: ToolRegistry) -> None:
    r.register("notes", description="记笔记", handler=lambda note="": f"saved: {note}")
    r.register("calc", description="表达式计算", handler=lambda expr="": "2")


mod_ok = types.SimpleNamespace(TOOL_NAMES=["notes", "calc"], register=_register_ok, __name__="mod_ok")


def _register_late(r: ToolRegistry) -> None:
    return None  # 故意什么都不登记


mod_late = types.SimpleNamespace(TOOL_NAMES=["missing"], register=_register_late, __name__="mod_late")

kv("discover 成功模块", reg.discover([mod_ok]))
try:
    reg.discover([mod_late])
    kv("漏登记检测", "未拦截（异常）")
except MissingRegistrationError as exc:
    kv("漏登记检测", f"{type(exc).__name__}: {exc}")
kv("当前可用工具", reg.available())

section("2. check_fn 门控：可选子系统不可用时不成为硬依赖，TTL 缓存隔离")
state = {"db": False}
reg.register("report-db", description="读成本数据库", handler=lambda: "rows",
             check_fn=lambda: state["db"])
kv("数据库关闭时可用工具", reg.available())
kv("不可用原因", dumps(reg.unavailable()))
state["db"] = True
reg.invalidate_checks()  # 模拟 TTL 过期后重新探测
kv("数据库恢复后可用工具", reg.available())


def broken_check() -> bool:
    raise ValueError("driver 缺失")


reg.register("legacy-db", description="旧库驱动", handler=lambda: "x", check_fn=broken_check)
kv("check_fn 抛异常按不可用处理", dumps(reg.unavailable()))

section("3. MCP 服务端握手：动态列工具 → 调用 → 断线摘除")
mcp = ToolRegistry()
remote_tools = {
    "mcp.search": ("企业内搜索", lambda query="": f"hit: {query}"),
    "mcp.vendor": ("供应商库查询", lambda vendor="": f"vendor: {vendor}"),
}
for name, (desc, fn) in remote_tools.items():
    mcp.register(name, description=desc, handler=fn, source="mcp")
kv("握手后工具清单", [e["name"] for e in mcp.describe()])
kv("调用 mcp.search", mcp.dispatch("mcp.search", {"query": "线束报价"}).as_text())

# MCP 断线：动态摘除两个远端工具，本地工具不受影响
for name in remote_tools:
    mcp.unregister(name)
kv("断线后工具清单", mcp.available())
kv("断线后分发远端工具", mcp.dispatch("mcp.search", {"query": "x"}).as_text())

section("4. 工具名冲突：重复注册直接报错，不静默覆盖")
try:
    mcp.register("notes", description="重复名", handler=lambda: "x")
    mcp.register("notes", description="第二次注册", handler=lambda: "y")
    kv("冲突检测", "未拦截（异常）")
except ValueError as exc:
    kv("冲突检测", type(exc).__name__ + ": " + str(exc)[:50])

section("5. 错误统一包装：任何 handler 异常都不炸掉循环，错误文本截断到上限")


def boom(**_: object) -> str:
    raise RuntimeError("上游成本服务超时")


reg2 = ToolRegistry()
reg2.register("fragile", description="脆弱工具", handler=boom)
res = reg2.dispatch("fragile", {})
kv("包装后 ok", res.ok)
kv("错误文本前缀", res.as_text().splitlines()[0][:60])
kv("分发日志", dumps([{"name": e["name"], "ok": e["ok"], "error": (e["error"] or "").splitlines()[0][:40]}
                     for e in reg2.dispatch_log]))

section("结论")
kv("一句话", "注册表是工具的唯一分发入口：导入即注册并做完整性校验，check_fn 带缓存做软门控；MCP/插件工具与内置工具走同一注册表，断线可动态摘除，handler 异常统一包装成工具结果")
