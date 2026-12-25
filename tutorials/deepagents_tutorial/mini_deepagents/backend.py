"""文件后端：MemoryBackend、DiskBackend 与 CompositeBackend。

真实 DeepAgents 的 BackendProtocol 同时提供同步与异步方法；教学版保留核心读写、
列目录、搜索和删除语义，便于离线观察结果。
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Protocol


def normalize_path(path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    parts: list[str] = []
    for item in path.split("/"):
        if item in ("", "."):
            continue
        if item == "..":
            if parts:
                parts.pop()
            continue
        parts.append(item)
    return "/" + "/".join(parts)


@dataclass
class FileEntry:
    path: str
    content: str


class Backend(Protocol):
    def ls(self, path: str) -> list[FileEntry]:
        ...

    def read(self, path: str) -> str:
        ...

    def write(self, path: str, content: str) -> None:
        ...

    def delete(self, path: str) -> None:
        ...

    def list_files(self) -> list[str]:
        ...


@dataclass
class MemoryBackend:
    """文件保存在内存字典中，适合演示权限、缓存与工具调用。"""

    files: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.files = {normalize_path(k): v for k, v in self.files.items()}

    def ls(self, path: str) -> list[FileEntry]:
        prefix = normalize_path(path).rstrip("/")
        prefix = "/" if prefix == "" else prefix
        entries: list[FileEntry] = []
        for file_path in sorted(self.files):
            if file_path == prefix:
                continue
            if prefix == "/" or file_path.startswith(prefix + "/"):
                entries.append(FileEntry(file_path, self.files[file_path]))
        return entries

    def read(self, path: str) -> str:
        key = normalize_path(path)
        if key not in self.files:
            raise FileNotFoundError(f"file not found: {key}")
        return self.files[key]

    def write(self, path: str, content: str) -> None:
        self.files[normalize_path(path)] = content

    def delete(self, path: str) -> None:
        key = normalize_path(path)
        if key not in self.files:
            raise FileNotFoundError(f"file not found: {key}")
        del self.files[key]

    def list_files(self) -> list[str]:
        return sorted(self.files)

    def glob(self, pattern: str) -> list[str]:
        pattern = normalize_path(pattern)
        return [p for p in self.list_files() if fnmatch.fnmatch(p, pattern)]

    def grep(self, pattern: str, path: str = "/") -> list[tuple[str, int, str]]:
        regex = re.compile(pattern)
        prefix = normalize_path(path).rstrip("/") or "/"
        hits: list[tuple[str, int, str]] = []
        for file_path in self.list_files():
            if prefix != "/" and not file_path.startswith(prefix + "/"):
                continue
            for lineno, line in enumerate(self.files[file_path].splitlines(), start=1):
                if regex.search(line):
                    hits.append((file_path, lineno, line))
        return hits


@dataclass
class DiskBackend:
    """文件保存在本地目录，所有路径限制在 root 之内。"""

    root_dir: Path

    def __post_init__(self) -> None:
        self.root_dir = Path(self.root_dir).resolve()

    def _resolve(self, path: str) -> Path:
        rel = normalize_path(path).lstrip("/")
        target = (self.root_dir / rel).resolve()
        if target != self.root_dir and self.root_dir not in target.parents:
            raise PermissionError(f"path escapes root: {path}")
        return target

    def ls(self, path: str) -> list[FileEntry]:
        base = self._resolve(path)
        if not base.exists():
            return []
        roots: Iterable[Path] = [base] if base.is_file() else sorted(base.rglob("*"))
        result: list[FileEntry] = []
        for item in roots:
            if item.is_file():
                rel = "/" + item.relative_to(self.root_dir).as_posix()
                result.append(FileEntry(rel, item.read_text(encoding="utf-8")))
        return result

    def read(self, path: str) -> str:
        target = self._resolve(path)
        if not target.exists():
            raise FileNotFoundError(f"file not found: {normalize_path(path)}")
        return target.read_text(encoding="utf-8")

    def write(self, path: str, content: str) -> None:
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def delete(self, path: str) -> None:
        target = self._resolve(path)
        if not target.exists():
            raise FileNotFoundError(f"file not found: {normalize_path(path)}")
        target.unlink()

    def list_files(self) -> list[str]:
        if not self.root_dir.exists():
            return []
        return sorted("/" + p.relative_to(self.root_dir).as_posix() for p in self.root_dir.rglob("*") if p.is_file())

    def glob(self, pattern: str) -> list[str]:
        pattern = normalize_path(pattern)
        return [p for p in self.list_files() if fnmatch.fnmatch(p, pattern)]

    def grep(self, pattern: str, path: str = "/") -> list[tuple[str, int, str]]:
        regex = re.compile(pattern)
        prefix = normalize_path(path).rstrip("/") or "/"
        hits: list[tuple[str, int, str]] = []
        for file_path in self.list_files():
            if prefix != "/" and not file_path.startswith(prefix + "/"):
                continue
            text = self.read(file_path)
            for lineno, line in enumerate(text.splitlines(), start=1):
                if regex.search(line):
                    hits.append((file_path, lineno, line))
        return hits


@dataclass
class CompositeBackend:
    """按路径前缀把请求路由到不同后端，模拟真实 CompositeBackend。"""

    default: Backend
    routes: dict[str, Backend] = field(default_factory=dict)

    def _route(self, path: str) -> tuple[Backend, str]:
        key = normalize_path(path)
        for prefix, backend in sorted(self.routes.items(), key=lambda item: len(item[0]), reverse=True):
            prefix = normalize_path(prefix).rstrip("/")
            if key == prefix or key.startswith(prefix + "/"):
                return backend, key
        return self.default, key

    def ls(self, path: str) -> list[FileEntry]:
        backend, key = self._route(path)
        return backend.ls(key)

    def read(self, path: str) -> str:
        backend, key = self._route(path)
        return backend.read(key)

    def write(self, path: str, content: str) -> None:
        backend, key = self._route(path)
        backend.write(key, content)

    def delete(self, path: str) -> None:
        backend, key = self._route(path)
        backend.delete(key)

    def list_files(self) -> list[str]:
        paths = list(self.default.list_files())
        for prefix, backend in self.routes.items():
            for file_path in backend.list_files():
                normalized_prefix = normalize_path(prefix).rstrip("/")
                if not file_path.startswith(normalized_prefix):
                    file_path = normalized_prefix + normalize_path(file_path)
                paths.append(file_path)
        return sorted(set(paths))