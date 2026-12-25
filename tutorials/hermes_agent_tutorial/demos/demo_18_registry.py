#!/usr/bin/env python3
"""demo_18_registry.py —— 第 18 章：工具注册表：导入即注册、check_fn 门控与统一错误包装。

对应章节：第 18 章（工具注册表：导入即注册）。
真实源码：tools/registry.py:129（discover_builtin_tools）、tools/registry.py:152（ToolEntry）、
tools/registry.py:50（_MAX_TOOL_ERROR_CHARS=2048）、tools/calls.py:71（_AGENT_LOOP_TOOLS）。
mini_hermes 模块：registry.py。
"""
from __future__ import annotations

import types

from _support import dumps, fresh_dir, kv, section

from mini_hermes.registry import AGENT_LOOP_TOOLS, MissingRegistrationError, ToolRegistry

work = fresh_dir("demo_18_registry")

section("1. 注册：显式 register 与装饰器两种入口")
reg = ToolRegistry()
reg.register("calc", description="计算成本差价", handler=lambda expr="": f"差价={expr}",
             parameters={"type": "object", "properties": {"expr": {"type": "string"}}})

@reg.tool("echo", description="回显文本", parameters={"type": "object", "properties": {"text": {"type": "string"}}})
def echo(text=""):
    return f"回显: {text}"

kv("schemas", dumps(reg.schemas()))
kv("describe", dumps(reg.describe()))

section("2. check_fn 门控：TTL 缓存，异常按不可用处理")
calls = {"n": 0}
def gate():
    calls["n"] += 1
    return calls["n"] % 2 == 1  # 第一次 True，缓存期内不再调用

reg.register("gated", description="带门控的工具", handler=lambda: "ok", check_fn=gate)
reg.clock = 0.0
kv("第一次 check", reg.check_status("gated"))
kv("缓存期内第二次 check（不再调 gate）", reg.check_status("gated"))
kv("gate 调用次数", calls["n"])
reg.clock = 31.0  # 越过 TTL
kv("TTL 过期后重检", reg.check_status("gated"))

def broken_gate():
    raise RuntimeError("依赖缺失")

reg.register("flaky", description="门控抛异常", handler=lambda: "ok", check_fn=broken_gate)
kv("异常按不可用", reg.check_status("flaky"))
kv("available", reg.available())
kv("unavailable", dumps(reg.unavailable()))

section("3. 分发：成功 / 未知 / 门控失败 / 异常统一包装")
kv("dispatch ok", reg.dispatch("calc", {"expr": "A-B"}).as_text())
kv("dispatch 未知", reg.dispatch("no_such_tool", {}).error)
kv("dispatch 门控失败", reg.dispatch("flaky", {}).error)

def boom():
    raise ValueError("计算翻车")

reg.register("boom", description="必抛异常", handler=boom)
res = reg.dispatch("boom", {})
kv("异常被包装", res.ok is False)
kv("错误前缀", (res.error or "")[:30])

section("4. discover：声明 TOOL_NAMES，少登记一个就报错")
disc = ToolRegistry()
mod_partial = types.SimpleNamespace(TOOL_NAMES=("alpha", "beta"))
def partial_register(r):
    r.register("alpha", description="已登记", handler=lambda: "1")
mod_partial.register = partial_register
try:
    disc.discover([mod_partial])
    kv("discover", "未报错（异常）")
except MissingRegistrationError:
    kv("discover 缺登记", "MissingRegistrationError: 声明 beta 但未登记")

mod_full = types.SimpleNamespace(TOOL_NAMES=("alpha", "beta"))
def full_register(r):
    r.register("alpha", description="已登记", handler=lambda: "1")
    r.register("beta", description="已登记", handler=lambda t="": t)
mod_full.register = full_register
disc2 = ToolRegistry()
kv("discover 全登记", disc2.discover([mod_full]))

section("5. 拦截工具集合：四个 agent 级工具不走注册表")
kv("AGENT_LOOP_TOOLS", sorted(AGENT_LOOP_TOOLS))

section("6. 动态摘除：MCP 断线时 unregister 工具")
reg.unregister("echo")
kv("摘除后 schemas 不含 echo", "echo" not in [s["name"] for s in reg.schemas()])
kv("摘除后分发", reg.dispatch("echo", {}).error)

section("结论")
kv("一句话", "工具经注册表统一暴露 schema 与分发；check_fn 带 TTL 缓存、异常按不可用，任何处理器异常都被包装成 ToolResult 不炸循环；四个 agent 级拦截工具由循环内联处理")
