from __future__ import annotations

import pytest

from mini_deepagents.backend import CompositeBackend, DiskBackend, MemoryBackend, normalize_path
from mini_deepagents.permissions import PermissionRule, evaluate_permission
from mini_deepagents.tools import ToolRegistry, ToolSpec, make_filesystem_tools
from mini_deepagents.types import ToolResult


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("a", "/a"), ("/a//b", "/a/b"), ("/a/b/../c", "/a/c"), ("/", "/"), ("/../x", "/x"), ("/a/./b/", "/a/b")],
)
def test_normalize_path(raw, expected):
    assert normalize_path(raw) == expected


def test_memory_backend_crud():
    backend = MemoryBackend(files={"a.md": "alpha"})
    assert backend.read("/a.md") == "alpha"
    backend.write("/docs/b.md", "beta\nalpha")
    assert backend.list_files() == ["/a.md", "/docs/b.md"]
    assert [e.path for e in backend.ls("/docs")] == ["/docs/b.md"]
    assert backend.glob("/docs/*.md") == ["/docs/b.md"]
    assert backend.grep("alpha", "/docs") == [("/docs/b.md", 2, "alpha")]
    backend.delete("/a.md")
    assert backend.list_files() == ["/docs/b.md"]
    with pytest.raises(FileNotFoundError):
        backend.read("/a.md")
    with pytest.raises(FileNotFoundError):
        backend.delete("/missing.md")


def test_memory_backend_ls_root_and_empty():
    backend = MemoryBackend(files={"/z.md": "z", "/dir/a.md": "a"})
    assert [e.path for e in backend.ls("/")] == ["/dir/a.md", "/z.md"]
    assert backend.ls("/empty") == []
    assert backend.grep("nomatch") == []


def test_disk_backend_roundtrip(tmp_path):
    backend = DiskBackend(tmp_path)
    backend.write("/docs/a.md", "# Alpha\nhello\n")
    backend.write("/docs/b.md", "without alpha\n")
    assert backend.read("/docs/a.md").startswith("# Alpha")
    assert backend.list_files() == ["/docs/a.md", "/docs/b.md"]
    assert [e.path for e in backend.ls("/")] == ["/docs/a.md", "/docs/b.md"]
    assert backend.glob("/docs/*.md") == ["/docs/a.md", "/docs/b.md"]
    assert backend.grep("alpha") == [("/docs/a.md", 1, "# Alpha")] or ("/docs/a.md", 1, "# Alpha") in backend.grep("Alpha")
    backend.delete("/docs/b.md")
    assert backend.list_files() == ["/docs/a.md"]
    with pytest.raises(FileNotFoundError):
        backend.read("/docs/b.md")


def test_disk_backend_path_stays_inside_root(tmp_path):
    backend = DiskBackend(tmp_path / "root")
    backend.write("/../escape.txt", "safe")
    assert (tmp_path / "root" / "escape.txt").exists()
    assert not (tmp_path / "escape.txt").exists()
    assert backend.ls("/missing") == []


def test_composite_backend_routes_longest_prefix():
    default = MemoryBackend()
    mem = MemoryBackend()
    other = MemoryBackend()
    backend = CompositeBackend(default=default, routes={"/memories/": mem, "/memories/private/": other})
    backend.write("/memories/a.txt", "m")
    backend.write("/memories/private/b.txt", "p")
    backend.write("/tmp/c.txt", "d")
    assert mem.read("/memories/a.txt") == "m"
    assert other.read("/memories/private/b.txt") == "p"
    assert default.read("/tmp/c.txt") == "d"
    assert backend.list_files() == ["/memories/a.txt", "/memories/private/b.txt", "/tmp/c.txt"]
    assert [e.path for e in backend.ls("/memories/private")] == ["/memories/private/b.txt"]


def test_composite_backend_route_exact_prefix():
    default = MemoryBackend()
    mem = MemoryBackend()
    backend = CompositeBackend(default=default, routes={"memories": mem})
    backend.write("/memories", "x")
    assert mem.read("/memories") == "x"
    assert default.list_files() == []


def test_permission_first_match_wins():
    rules = [
        PermissionRule(["write"], ["/secrets/**"], "deny"),
        PermissionRule(["write"], ["/secrets/public/**"], "allow"),
        PermissionRule(["read"], ["/secrets/**"], "interrupt"),
    ]
    assert evaluate_permission(rules, "write", "/secrets/a.txt") == "deny"
    assert evaluate_permission(rules, "write", "/secrets/public/a.txt") == "deny"
    assert evaluate_permission(rules, "read", "/secrets/a.txt") == "interrupt"
    assert evaluate_permission(rules, "write", "/app/a.txt") == "allow"


def test_permission_default_and_op_filter():
    rules = [PermissionRule(["write"], ["/readonly/**"], "deny")]
    assert evaluate_permission(rules, "read", "/readonly/a.txt") == "allow"
    assert evaluate_permission([], "write", "/anything") == "allow"


def test_tool_registry_operations():
    def dummy(args):
        return ToolResult("ok")

    t1 = ToolSpec("a", "A", {}, dummy)
    t2 = ToolSpec("b", "B", {}, dummy)
    registry = ToolRegistry([t1, t2])
    assert registry.names() == ["a", "b"]
    assert registry.get("a") is t1
    assert registry.get("missing") is None
    assert [t.name for t in registry.select(include=["b"])] == ["b"]
    assert [t.name for t in registry.select(exclude=["a"])] == ["b"]
    with pytest.raises(ValueError):
        registry.register(t1)


def test_filesystem_tools_roundtrip():
    backend = MemoryBackend()
    tools = {t.name: t for t in make_filesystem_tools(backend)}
    assert set(tools) == {"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep"}
    assert "wrote 5 chars" in tools["write_file"].func({"file_path": "/a.txt", "content": "hello"})
    assert tools["read_file"].func({"file_path": "/a.txt"}) == "hello"
    assert tools["edit_file"].func({"file_path": "/a.txt", "old_string": "hello", "new_string": "world"}) == "edited /a.txt"
    assert backend.read("/a.txt") == "world"
    assert "/a.txt" in tools["ls"].func({"path": "/"})
    assert tools["glob"].func({"pattern": "/*.txt"}) == "/a.txt"
    assert "world" in tools["grep"].func({"pattern": "world"})
    tools["delete"].func({"file_path": "/a.txt"})
    assert backend.list_files() == []
    assert tools["ls"].func({"path": "/"}) == "(empty)"
    assert tools["glob"].func({"pattern": "/none/*"}) == "(no matches)"
    assert tools["grep"].func({"pattern": "zzz"}) == "(no matches)"


def test_edit_file_requires_unique_match():
    backend = MemoryBackend(files={"/a.txt": "x x"})
    tools = {t.name: t for t in make_filesystem_tools(backend)}
    with pytest.raises(ValueError) as exc:
        tools["edit_file"].func({"file_path": "/a.txt", "old_string": "x", "new_string": "y"})
    assert "exactly once" in str(exc.value)