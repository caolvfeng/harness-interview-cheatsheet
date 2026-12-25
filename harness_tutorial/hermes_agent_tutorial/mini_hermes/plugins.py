"""mini_hermes.plugins —— 插件三种发现来源、上下文 API 与“单选”约束。

真实源码：hermes_cli/plugins.py（PluginManager、LoadedPlugin、discover_plugins）、
agent/agent_init_plugin_deps.py、agent/memory_provider.py（外部记忆提供者单选）、
agent/context_engine（ContextEngine ABC，上下文引擎单选）。
讲义第 4、16 章逐段讲。
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from .registry import ToolRegistry


class PluginConflictError(RuntimeError):
    pass


@dataclass
class PluginRecord:
    name: str
    source: str                 # user | project | entry_point
    path: str
    loaded: bool = False
    tools: list[str] = field(default_factory=list)
    hooks: list[str] = field(default_factory=list)
    commands: list[str] = field(default_factory=list)
    error: str = ""


class PluginContext:
    """传给插件 register(ctx) 的上下文 API：只能拿到“注册面”，碰不到 agent 内部状态。"""

    def __init__(self, name: str, manager: "PluginManager"):
        self.name = name
        self.manager = manager

    def register_tool(self, tool_name: str, handler: Callable[..., Any], *, description: str,
                      parameters: dict[str, Any] | None = None, toolset: str | None = None) -> None:
        self.manager.registry.register(tool_name, description=description, handler=handler, parameters=parameters,
                                       toolset=toolset or f"plugin:{self.name}", source="plugin")
        self.manager.records[self.name].tools.append(tool_name)

    def register_hook(self, event: str, fn: Callable[[dict[str, Any]], Any]) -> None:
        if event == "pre_tool_call":
            self.manager.hooks.on_pre(self.name, fn)
        elif event == "post_tool_call":
            self.manager.hooks.on_post(self.name, fn)
        else:
            self.manager.extra_hooks.setdefault(event, []).append((self.name, fn))
        self.manager.records[self.name].hooks.append(event)

    def register_command(self, command: str, fn: Callable[..., Any], *, description: str = "") -> None:
        self.manager.commands[command] = {"handler": fn, "description": description, "plugin": self.name}
        self.manager.records[self.name].commands.append(command)

    def select_memory_provider(self, provider: Any) -> None:
        if self.manager.selected_provider is not None:
            raise PluginConflictError(
                f"记忆提供者是单选：已由 {self.manager.selected_provider[0]} 选择 {self.manager.selected_provider[1]!r}，"
                f"插件 {self.name} 不能再选 {getattr(provider, 'name', provider)!r}"
            )
        self.manager.selected_provider = (self.name, getattr(provider, "name", str(provider)), provider)

    def select_context_engine(self, engine: Any) -> None:
        if self.manager.selected_engine is not None:
            raise PluginConflictError(f"上下文引擎是单选：已由 {self.manager.selected_engine[0]} 选择，插件 {self.name} 不能再选")
        self.manager.selected_engine = (self.name, getattr(engine, "name", str(engine)), engine)


class PluginManager:
    def __init__(self, home, *, registry: ToolRegistry | None = None, hooks: Any = None):
        self.home = home
        self.registry = registry or ToolRegistry()
        from .approval import HookBus
        self.hooks = hooks or HookBus()
        self.commands: dict[str, dict[str, Any]] = {}
        self.extra_hooks: dict[str, list[tuple[str, Callable[..., Any]]]] = {}
        self.records: dict[str, PluginRecord] = {}
        self.selected_provider: tuple[str, str, Any] | None = None
        self.selected_engine: tuple[str, str, Any] | None = None

    # ── 三种发现来源 ─────────────────────────────────────────────────────
    def discover(self, *, project_dir: Path | str | None = None, entry_points: list[tuple[str, str]] | None = None) -> list[dict[str, str]]:
        found: list[dict[str, str]] = []
        for p in sorted(Path(self.home.plugins_dir).glob("*/plugin.py")) if Path(self.home.plugins_dir).is_dir() else []:
            found.append({"name": p.parent.name, "source": "user", "path": str(p)})
        if project_dir:
            pdir = Path(project_dir) / ".hermes" / "plugins"
            if pdir.is_dir():
                for d in sorted(x for x in pdir.iterdir() if x.is_dir() and (x / "plugin.py").is_file()):
                    found.append({"name": d.name, "source": "project", "path": str(d / "plugin.py")})
        for name, module in entry_points or []:  # pip entry point 的替身：("name", "module.path")
            found.append({"name": name, "source": "entry_point", "path": module})
        seen: dict[str, dict[str, str]] = {}
        for item in found:  # 后发现的同名插件覆盖前者（project > user > entry_point 由调用顺序决定）
            seen.setdefault(item["name"], item)
            if item["source"] == "project":
                seen[item["name"]] = item
        return [seen[k] for k in sorted(seen)]

    def load(self, discovered: list[dict[str, str]], *, enabled: set[str] | None = None) -> list[PluginRecord]:
        for item in discovered:
            name = item["name"]
            if enabled is not None and name not in enabled:
                continue
            rec = self.records.get(name) or PluginRecord(name=name, source=item["source"], path=item["path"])
            self.records[name] = rec
            try:
                if item["source"] == "entry_point":
                    module = __import__(item["path"], fromlist=["register"])
                else:
                    spec = importlib.util.spec_from_file_location(f"hermes_plugin_{name}", item["path"])
                    if spec is None or spec.loader is None:
                        raise ImportError(f"无法加载 {item['path']}")
                    module: ModuleType = importlib.util.module_from_spec(spec)
                    sys.modules[spec.name] = module
                    spec.loader.exec_module(module)
                register = getattr(module, "register", None)
                if register is None:
                    raise AttributeError("插件缺少 register(ctx)")
                register(PluginContext(name, self))
                rec.loaded = True
            except Exception as exc:  # 插件加载失败不能拖垮主程序
                rec.loaded = False
                rec.error = f"{type(exc).__name__}: {exc}"
        return list(self.records.values())

    def run_command(self, command: str, *args: Any) -> Any:
        entry = self.commands.get(command)
        if not entry:
            raise KeyError(f"未知命令 {command}")
        return entry["handler"](*args)

    def summary(self) -> list[dict[str, Any]]:
        return [{"name": r.name, "source": r.source, "loaded": r.loaded, "tools": r.tools, "hooks": r.hooks,
                 "commands": r.commands, "error": r.error} for r in self.records.values()]