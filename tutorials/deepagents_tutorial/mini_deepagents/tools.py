"""工具定义与工具注册表，以及默认文件系统工具。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .backend import Backend, normalize_path
from .types import ToolResult

ToolFunc = Callable[[dict[str, Any]], str | ToolResult]


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    func: ToolFunc = field(repr=False)

    def summary(self) -> str:
        return f"{self.name}: {self.description}"


class ToolRegistry:
    def __init__(self, tools: list[ToolSpec] | None = None) -> None:
        self._tools: dict[str, ToolSpec] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: ToolSpec) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def select(self, include: list[str] | None = None, exclude: list[str] | None = None) -> list[ToolSpec]:
        result = []
        for tool in self._tools.values():
            if include is not None and tool.name not in include:
                continue
            if exclude is not None and tool.name in exclude:
                continue
            result.append(tool)
        return result


def make_filesystem_tools(backend: Backend) -> list[ToolSpec]:
    def ls(args: dict[str, Any]) -> str:
        entries = backend.ls(args.get("path", "/"))
        if not entries:
            return "(empty)"
        return "\n".join(entry.path for entry in entries)

    def read_file(args: dict[str, Any]) -> str:
        content = backend.read(args["file_path"])
        return content

    def write_file(args: dict[str, Any]) -> str:
        path = normalize_path(args["file_path"])
        backend.write(path, args["content"])
        return f"wrote {len(args['content'])} chars to {path}"

    def edit_file(args: dict[str, Any]) -> str:
        path = normalize_path(args["file_path"])
        old = args["old_string"]
        new = args["new_string"]
        content = backend.read(path)
        count = content.count(old)
        if count != 1:
            raise ValueError(f"old_string must match exactly once, got {count}")
        backend.write(path, content.replace(old, new, 1))
        return f"edited {path}"

    def delete(args: dict[str, Any]) -> str:
        path = normalize_path(args["file_path"])
        backend.delete(path)
        return f"deleted {path}"

    def glob(args: dict[str, Any]) -> str:
        method = getattr(backend, "glob", None)
        paths = method(args["pattern"]) if method else []
        return "\n".join(paths) if paths else "(no matches)"

    def grep(args: dict[str, Any]) -> str:
        method = getattr(backend, "grep", None)
        hits = method(args["pattern"], args.get("path", "/")) if method else []
        return "\n".join(f"{path}#{lineno}: {line}" for path, lineno, line in hits) if hits else "(no matches)"

    return [
        ToolSpec("ls", "列出目录下的文件", {"type": "object", "properties": {"path": {"type": "string"}}}, ls),
        ToolSpec("read_file", "读取文件", {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}, read_file),
        ToolSpec(
            "write_file",
            "写入文件（覆盖）",
            {"type": "object", "properties": {"file_path": {"type": "string"}, "content": {"type": "string"}}, "required": ["file_path", "content"]},
            write_file,
        ),
        ToolSpec(
            "edit_file",
            "替换文件中唯一匹配的字符串",
            {
                "type": "object",
                "properties": {"file_path": {"type": "string"}, "old_string": {"type": "string"}, "new_string": {"type": "string"}},
                "required": ["file_path", "old_string", "new_string"],
            },
            edit_file,
        ),
        ToolSpec("delete", "删除文件", {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}, delete),
        ToolSpec("glob", "按通配模式查找文件", {"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]}, glob),
        ToolSpec("grep", "按正则搜索文件内容", {"type": "object", "properties": {"pattern": {"type": "string"}, "path": {"type": "string"}}, "required": ["pattern"]}, grep),
    ]