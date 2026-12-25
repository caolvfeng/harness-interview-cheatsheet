#!/usr/bin/env python3
"""demo_04_profiles_plugins.py —— 第 4 章：profile 隔离的 HERMES_HOME、集中默认配置与插件加载。

对应章节：第 4 章（profile 隔离与 home 路径派生、插件三种发现来源与加载）、第 10 章（配置装进 AIAgent）。
真实源码：hermes_constants.py（路径解析）、hermes_cli/config_defaults.py（默认值）、
agent/agent_init.py（把配置装进 AIAgent）、hermes_cli/plugins.py（PluginManager、discover_plugins）、
agent/agent_init_plugin_deps.py。mini_hermes 模块：config.py、plugins.py。
"""
from __future__ import annotations

import sys
from pathlib import Path

from _support import dumps, fresh_dir, kv, section

from mini_hermes import HermesConfig, HermesHome, ProfileManager
from mini_hermes.plugins import PluginManager
from mini_hermes.registry import ToolRegistry

work = fresh_dir("demo_04_profiles_plugins")

section("1. 集中默认值：一次运行的可调参数都收敛在 HermesConfig")
cfg = HermesConfig()
kv("profile", cfg.profile)
kv("max_turns（迭代预算上限）", cfg.max_turns)
kv("preflight_compact_ratio（50% 预检）", cfg.preflight_compact_ratio)
kv("hygiene_compact_ratio（85% 卫生压缩）", cfg.hygiene_compact_ratio)
kv("keep_last_messages", cfg.keep_last_messages)
kv("context_window（token）", cfg.context_window)
kv("memory_char_limit / user_char_limit", f"{cfg.memory_char_limit} / {cfg.user_char_limit}")
kv("fallback_providers", dumps(cfg.fallback_providers))

section("2. with_：以不可变替换派生一份改后的配置，原配置不变")
cfg_cost = cfg.with_(max_turns=20, profile="cost", context_window=16000)
kv("派生后 max_turns", cfg_cost.max_turns)
kv("派生后 profile", cfg_cost.profile)
kv("派生后 context_window", cfg_cost.context_window)
kv("原配置 max_turns 未变", cfg.max_turns)
kv("原配置 profile 未变", cfg.profile)

section("3. HermesHome：所有落盘路径由 home 根目录派生，不越出 profile 边界")
home = HermesHome(work / "main").ensure()
kv("memory_path", str(home.memory_path))
kv("user_path", str(home.user_path))
kv("sessions_db", str(home.sessions_db))
kv("skills_dir", str(home.skills_dir))
kv("plugins_dir", str(home.plugins_dir))
kv("cron_jobs_path", str(home.cron_jobs_path))
kv("soul_path", str(home.soul_path))

section("4. ProfileManager：hermes -p <name> 的实现，两个 profile 文件系统层面互不可见")
pm = ProfileManager(work / "profiles_root")
home_main = pm.home("main").ensure()
home_cost = pm.home("cost").ensure()
home_main.memory_path.write_text("main 画像：成本工程师，常用 Python", encoding="utf-8")
kv("main 记忆存在", home_main.memory_path.is_file())
kv("cost 记忆路径", str(home_cost.memory_path))
kv("cost 目录下看不到 main 记忆", not home_cost.memory_path.is_file())
kv("list_profiles", dumps(pm.list_profiles()))
kv("main 与 cost 的 sessions_db 互不相同", home_main.sessions_db != home_cost.sessions_db)

section("5. 插件：三种发现来源 user / project / entry_point，假插件在 fresh_dir 内动态写盘")
plugin_home = HermesHome(work / "plugin_home").ensure()

def _write(rel: str, text: str) -> Path:
    p = work / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p

# user 来源：<home>/plugins/<name>/plugin.py
_write("plugin_home/plugins/hello/plugin.py", """
def register(ctx):
    ctx.register_tool("hello_tool", lambda who="": f"OK:{who}", description="问候工具",
                      parameters={"type": "object", "properties": {"who": {"type": "string"}}})
    ctx.register_hook("pre_tool_call", lambda payload: None)
    ctx.register_command("hello", lambda: "hello-cmd", description="打招呼命令")
    class _Provider:
        name = "notes"
    ctx.select_memory_provider(_Provider())
""")
# project 来源：<project_dir>/.hermes/plugins/<name>/plugin.py
_write("project/.hermes/plugins/welcome/plugin.py", """
def register(ctx):
    class _Provider:
        name = "wiki"
    ctx.select_memory_provider(_Provider())  # 单选冲突：第二个提供者在 register 内失败
    ctx.register_tool("welcome_tool", lambda: "welcome", description="欢迎工具")
    ctx.register_command("welcome", lambda: "welcome-cmd")
""")
# entry_point 来源：pip 入口的替身，模块路径直接 import
_write("ep_src/mod_ep.py", """
def register(ctx):
    ctx.register_tool("ep_tool", lambda: "ep-ok", description="entry_point 工具")
""")
sys.path.insert(0, str(work / "ep_src"))
# 坏插件：模块级直接抛错，加载失败但不影响其它插件
_write("plugin_home/plugins/broken/plugin.py", "raise RuntimeError(\"插件初始化失败\")\n")

registry = ToolRegistry()
manager = PluginManager(home=plugin_home, registry=registry)
found = manager.discover(project_dir=work / "project", entry_points=[("ep", "mod_ep")])
kv("发现来源", dumps([{"name": f["name"], "source": f["source"]} for f in found]))
records = manager.load(found)

section("6. 加载后：插件工具进注册表可 dispatch，命令与 hook 留痕")
kv("注册表可用工具", dumps(registry.available()))
res = registry.dispatch("hello_tool", {"who": "成本"})
kv("插件工具分发", dumps({"ok": res.ok, "content": res.content}))
kv("插件命令执行", manager.run_command("hello"))
kv("pre_tool_call hook 归属", [name for name, _ in manager.hooks.pre])
kv("已选记忆提供者", dumps({"plugin": manager.selected_provider[0], "name": manager.selected_provider[1]}))

section("7. 单选约束与坏插件隔离：第二个提供者冲突记为加载失败，坏插件不拖垮其它插件")
by_name = {r.name: r for r in records}
kv("welcome 是否加载失败", not by_name["welcome"].loaded)
kv("welcome 失败原因类型", by_name["welcome"].error.split(":")[0])
kv("冲突信息含单选说明", "单选" in by_name["welcome"].error)
kv("broken 是否加载失败", not by_name["broken"].loaded)
kv("broken 失败原因类型", by_name["broken"].error.split(":")[0])
kv("hello / ep 仍正常加载", dumps({"hello": by_name["hello"].loaded, "ep": by_name["ep"].loaded}))
kv("summary", dumps(manager.summary()))

section("结论")
kv("一句话", "配置是不可变值对象，profile 决定 HERMES_HOME 根目录；插件从 user/project/entry_point 三个来源发现，注册面只暴露工具/hook/命令与单选提供者接口，单个插件失败被隔离，不影响主程序和其它插件")
