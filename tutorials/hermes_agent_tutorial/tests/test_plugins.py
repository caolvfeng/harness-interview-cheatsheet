"""tests/test_plugins.py —— 插件发现、上下文注册面、单选约束与加载容错。"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes.plugins import PluginConflictError, PluginContext, PluginManager, PluginRecord
from mini_hermes.registry import ToolRegistry


def _write_plugin(dir_path: Path, name: str, body: str) -> Path:
    d = dir_path / name
    d.mkdir(parents=True)
    p = d / "plugin.py"
    p.write_text(body, encoding="utf-8")
    return p


class TestPluginContext(unittest.TestCase):
    def setUp(self):
        self.mgr = PluginManager(home=None)
        self.mgr.records["alpha"] = PluginRecord(name="alpha", source="user", path="")

    def test_register_tool(self):
        ctx = PluginContext("alpha", self.mgr)
        ctx.register_tool("alpha_echo", lambda: "hi", description="插件工具")
        self.assertIn("alpha_echo", self.mgr.registry.entries)
        self.assertEqual(self.mgr.records["alpha"].tools, ["alpha_echo"])

    def test_register_hooks(self):
        ctx = PluginContext("alpha", self.mgr)
        ctx.register_hook("pre_tool_call", lambda p: None)
        ctx.register_hook("post_tool_call", lambda p: None)
        ctx.register_hook("custom_event", lambda p: None)
        self.assertEqual(len(self.mgr.hooks.pre), 1)
        self.assertEqual(len(self.mgr.hooks.post), 1)
        self.assertIn("custom_event", self.mgr.extra_hooks)

    def test_register_command(self):
        ctx = PluginContext("alpha", self.mgr)
        ctx.register_command("hello", lambda: "world", description="打招呼")
        self.assertEqual(self.mgr.commands["hello"]["plugin"], "alpha")
        self.assertEqual(self.mgr.run_command("hello"), "world")

    def test_memory_provider_single_select(self):
        ctx = PluginContext("a", self.mgr)
        ctx.select_memory_provider(type("P", (), {"name": "notes"})())
        with self.assertRaises(PluginConflictError):
            ctx2 = PluginContext("b", self.mgr)
            ctx2.select_memory_provider(type("Q", (), {"name": "notes2"})())

    def test_context_engine_single_select(self):
        ctx = PluginContext("a", self.mgr)
        ctx.select_context_engine(type("E", (), {"name": "eng"})())
        with self.assertRaises(PluginConflictError):
            PluginContext("b", self.mgr).select_context_engine(type("F", (), {"name": "eng2"})())


class TestDiscover(unittest.TestCase):
    def test_sources_listed(self):
        root = Path(mkdtemp())
        home_plugins = root / "plugins"
        home_plugins.mkdir()
        _write_plugin(home_plugins, "alpha", "def register(ctx):\n    pass")
        project = root / ".hermes" / "plugins"
        _write_plugin(project, "beta", "def register(ctx):\n    pass")
        mgr = PluginManager(home=type("H", (), {"plugins_dir": str(home_plugins)})())
        found = mgr.discover(project_dir=root, entry_points=[("gamma", "some.module")])
        names = {f["name"]: f["source"] for f in found}
        self.assertEqual(names["alpha"], "user")
        self.assertEqual(names["beta"], "project")
        self.assertEqual(names["gamma"], "entry_point")

    def test_project_overrides_user(self):
        root = Path(mkdtemp())
        home_plugins = root / "plugins"
        home_plugins.mkdir()
        _write_plugin(home_plugins, "shared", "def register(ctx):\n    pass")
        project = root / ".hermes" / "plugins"
        _write_plugin(project, "shared", "def register(ctx):\n    pass")
        mgr = PluginManager(home=type("H", (), {"plugins_dir": str(home_plugins)})())
        found = mgr.discover(project_dir=root)
        self.assertEqual(found[0]["source"], "project")


class TestLoad(unittest.TestCase):
    def test_load_plugin_registers_tool(self):
        root = Path(mkdtemp())
        pdir = root / "plugins"
        body = (
            "def register(ctx):\n"
            "    ctx.register_tool('plugin_tool', lambda: 42, description='t')\n"
        )
        _write_plugin(pdir, "alpha", body)
        mgr = PluginManager(home=type("H", (), {"plugins_dir": str(pdir)})())
        found = mgr.discover()
        records = mgr.load(found)
        self.assertTrue(records[0].loaded)
        self.assertIn("plugin_tool", mgr.registry.entries)

    def test_missing_register_captured_as_error(self):
        root = Path(mkdtemp())
        pdir = root / "plugins"
        _write_plugin(pdir, "broken", "VALUE = 1\n")
        mgr = PluginManager(home=type("H", (), {"plugins_dir": str(pdir)})())
        records = mgr.load(mgr.discover())
        self.assertFalse(records[0].loaded)
        self.assertIn("register", records[0].error)

    def test_enabled_filter(self):
        root = Path(mkdtemp())
        pdir = root / "plugins"
        _write_plugin(pdir, "alpha", "def register(ctx):\n    pass")
        mgr = PluginManager(home=type("H", (), {"plugins_dir": str(pdir)})())
        found = mgr.discover()
        records = mgr.load(found, enabled=set())
        self.assertEqual(records, [])

    def test_unknown_command_raises(self):
        mgr = PluginManager(home=None)
        with self.assertRaises(KeyError):
            mgr.run_command("nope")

    def test_summary(self):
        root = Path(mkdtemp())
        pdir = root / "plugins"
        _write_plugin(pdir, "alpha", "def register(ctx):\n    pass")
        mgr = PluginManager(home=type("H", (), {"plugins_dir": str(pdir)})())
        mgr.load(mgr.discover())
        summary = mgr.summary()
        self.assertEqual(summary[0]["name"], "alpha")


if __name__ == "__main__":
    unittest.main()
