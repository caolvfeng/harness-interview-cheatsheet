"""虚拟沙箱与虚拟 shell。

真实 DeerFlow：SandboxProvider 抽象 + LocalSandboxProvider/AioSandboxProvider；
线程路径映射到 /mnt/user-data/{workspace,uploads,outputs}，技能挂到 /mnt/skills。
mini 版本用内存文件系统实现相同路径契约、只读挂载、租约与命令边界，便于离线测试。
"""
from __future__ import annotations

import posixpath
import shlex
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable

MOUNT_ROOTS = (
    "/mnt/user-data/workspace",
    "/mnt/user-data/uploads",
    "/mnt/user-data/outputs",
    "/mnt/skills",
    "/home/user",
)
READ_ONLY_ROOTS = ("/mnt/skills",)
DEFAULT_CWD = "/mnt/user-data/workspace"


class SandboxError(RuntimeError):
    pass


class SandboxPathError(SandboxError):
    pass


class SandboxCapacityError(SandboxError):
    pass


class SandboxNotFoundError(SandboxError):
    pass


class ShellSecurityError(SandboxError):
    pass


@dataclass
class ShellResult:
    command: str
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    cwd: str = DEFAULT_CWD

    def to_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "cwd": self.cwd,
        }


class VirtualPathMapper:
    """把 Agent 看到的虚拟路径映射到线程物理目录（仅用于展示），并做越界检查。"""

    def __init__(self, thread_id: str, physical_base: str | None = None) -> None:
        self.thread_id = thread_id
        self.physical_base = physical_base or f".deer-flow/threads/{thread_id}/user-data"

    def canonical(self, path: str | None, *, cwd: str = DEFAULT_CWD) -> str:
        raw = (path or ".").replace("\\", "/")
        if not raw.startswith("/"):
            raw = posixpath.join(cwd, raw)
        normalized = posixpath.normpath(raw)
        if normalized == "/mnt/user-data":
            return normalized
        if normalized not in MOUNT_ROOTS and not any(normalized.startswith(root + "/") for root in MOUNT_ROOTS):
            raise SandboxPathError(f"路径越界或未挂载：{path}")
        return normalized

    def to_physical(self, virtual_path: str) -> str:
        canonical = self.canonical(virtual_path)
        if canonical.startswith("/mnt/user-data/"):
            suffix = canonical[len("/mnt/user-data/"):]
            return f"{self.physical_base}/{suffix}"
        if canonical.startswith("/mnt/skills"):
            suffix = canonical[len("/mnt/skills"):].lstrip("/")
            return f"skills/{suffix}".rstrip("/")
        return f"home/{canonical[len('/home/'):]}"


class VirtualSandbox:
    """线程隔离的内存文件系统；不接触宿主真实磁盘。"""

    def __init__(self, thread_id: str, *, physical_base: str | None = None) -> None:
        self.thread_id = thread_id
        self.mapper = VirtualPathMapper(thread_id, physical_base)
        self.dirs: set[str] = set(MOUNT_ROOTS) | {"/mnt/user-data"}
        self.files: dict[str, str] = {}
        self.command_history: list[dict[str, Any]] = []
        self.released = False

    def _check_open(self) -> None:
        if self.released:
            raise SandboxError(f"沙箱已释放：{self.thread_id}")

    def _writable(self, canonical: str, *, provision: bool = False) -> None:
        if provision:
            return
        if any(canonical == root or canonical.startswith(root + "/") for root in READ_ONLY_ROOTS):
            raise SandboxPathError(f"只读挂载，禁止写入：{canonical}")

    def _parent(self, path: str) -> str:
        parent = posixpath.dirname(path)
        return parent or "/"

    def mkdir(self, path: str, *, parents: bool = True, provision: bool = False) -> str:
        self._check_open()
        canonical = self.mapper.canonical(path)
        self._writable(canonical, provision=provision)
        if not parents and self._parent(canonical) not in self.dirs:
            raise SandboxPathError(f"父目录不存在：{canonical}")
        current = canonical
        while current and current != "/":
            self.dirs.add(current)
            if not parents:
                break
            current = self._parent(current)
        return canonical

    def write_file(self, path: str, content: str | bytes, *, provision: bool = False) -> str:
        self._check_open()
        canonical = self.mapper.canonical(path)
        self._writable(canonical, provision=provision)
        if canonical == "/mnt/user-data":
            raise SandboxPathError("不能把 /mnt/user-data 当文件写")
        self.mkdir(self._parent(canonical), provision=provision)
        if isinstance(content, bytes):
            content = content.decode("utf-8")
        self.files[canonical] = content
        return canonical

    def read_file(self, path: str) -> str:
        self._check_open()
        canonical = self.mapper.canonical(path)
        if canonical not in self.files:
            raise FileNotFoundError(f"文件不存在：{canonical}")
        return self.files[canonical]

    def exists(self, path: str) -> bool:
        canonical = self.mapper.canonical(path)
        return canonical in self.files or canonical in self.dirs

    def list_dir(self, path: str = DEFAULT_CWD) -> list[dict[str, Any]]:
        self._check_open()
        canonical = self.mapper.canonical(path)
        if canonical in self.files:
            raise NotADirectoryError(canonical)
        if canonical not in self.dirs:
            raise FileNotFoundError(f"目录不存在：{canonical}")
        entries: list[dict[str, Any]] = []
        prefix = canonical.rstrip("/") + "/"
        children: dict[str, str] = {}
        for d in self.dirs:
            if d.startswith(prefix):
                rest = d[len(prefix):]
                if rest and "/" not in rest:
                    children[rest] = "dir"
        for f in self.files:
            if f.startswith(prefix):
                rest = f[len(prefix):]
                if rest and "/" not in rest:
                    children[rest] = "file"
        for name in sorted(children):
            entries.append({"name": name, "type": children[name]})
        return entries

    def str_replace(self, path: str, old: str, new: str, *, expected_count: int | None = None) -> str:
        self._check_open()
        text = self.read_file(path)
        count = text.count(old)
        if count == 0:
            raise ValueError(f"未找到待替换片段：{old!r}")
        if expected_count is not None and count != expected_count:
            raise ValueError(f"替换次数不匹配：期望 {expected_count}，实际 {count}")
        self.write_file(path, text.replace(old, new))
        return f"replaced {count} occurrence(s) in {self.mapper.canonical(path)}"

    def delete(self, path: str) -> None:
        self._check_open()
        canonical = self.mapper.canonical(path)
        self._writable(canonical)
        if canonical in self.files:
            del self.files[canonical]
            return
        raise FileNotFoundError(f"文件不存在：{canonical}")

    def snapshot(self) -> dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "dirs": sorted(self.dirs),
            "files": {k: self.files[k] for k in sorted(self.files)},
        }


class VirtualShell:
    """在 VirtualSandbox 上执行受限命令；不支持真实子进程与网络。"""

    ALLOWED = {"pwd", "echo", "ls", "cat", "mkdir", "write", "wc", "grep", "rm", "cd", "head"}
    FORBIDDEN_TOKENS = (";", "|", "`", "$(", "&>", "2>")

    def __init__(self, sandbox: VirtualSandbox, *, cwd: str = DEFAULT_CWD) -> None:
        self.sandbox = sandbox
        self.cwd = cwd

    def _resolve(self, path: str | None) -> str:
        return self.sandbox.mapper.canonical(path, cwd=self.cwd)

    def _run_one(self, argv: list[str]) -> tuple[int, str, str]:
        if not argv:
            return 0, "", ""
        cmd, args = argv[0], argv[1:]
        if cmd not in self.ALLOWED:
            return 127, "", f"{cmd}: command not found (allowed: {', '.join(sorted(self.ALLOWED))})"
        try:
            if cmd == "pwd":
                return 0, self.cwd + "\n", ""
            if cmd == "cd":
                target = self._resolve(args[0] if args else "/mnt/user-data/workspace")
                if target not in self.sandbox.dirs:
                    return 1, "", f"cd: no such directory: {target}\n"
                self.cwd = target
                return 0, "", ""
            if cmd == "echo":
                return 0, " ".join(args) + "\n", ""
            if cmd == "ls":
                target = self._resolve(args[0] if args and not args[0].startswith("-") else ".")
                entries = self.sandbox.list_dir(target)
                return 0, "".join(f"{e['name']}{'/' if e['type'] == 'dir' else ''}\n" for e in entries), ""
            if cmd == "mkdir":
                parents = "-p" in args
                paths = [a for a in args if a != "-p"]
                if not paths:
                    return 1, "", "mkdir: missing operand\n"
                for p in paths:
                    self.sandbox.mkdir(self._resolve(p), parents=parents)
                return 0, "", ""
            if cmd == "cat":
                if not args:
                    return 1, "", "cat: missing operand\n"
                return 0, "".join(self.sandbox.read_file(self._resolve(p)) for p in args), ""
            if cmd == "head":
                n = 10
                paths = []
                idx = 0
                while idx < len(args):
                    if args[idx] == "-n" and idx + 1 < len(args):
                        n = int(args[idx + 1])
                        idx += 2
                    else:
                        paths.append(args[idx])
                        idx += 1
                if not paths:
                    return 1, "", "head: missing operand\n"
                text = self.sandbox.read_file(self._resolve(paths[0]))
                return 0, "".join(text.splitlines(keepends=True)[:n]), ""
            if cmd == "write":
                if len(args) < 2:
                    return 1, "", "write: usage: write <path> <text>\n"
                path, text = args[0], " ".join(args[1:])
                self.sandbox.write_file(self._resolve(path), text + ("" if text.endswith("\n") else "\n"))
                return 0, "", ""
            if cmd == "wc":
                if "-c" not in args or len(args) < 2:
                    return 1, "", "wc: usage: wc -c <path>\n"
                data = self.sandbox.read_file(self._resolve(args[-1]))
                return 0, f"{len(data.encode('utf-8'))} {args[-1]}\n", ""
            if cmd == "grep":
                if len(args) < 2:
                    return 1, "", "grep: usage: grep <pattern> <path>\n"
                pattern, path = args[0], args[1]
                lines = self.sandbox.read_file(self._resolve(path)).splitlines()
                matched = [line for line in lines if pattern in line]
                return (0 if matched else 1), "".join(line + "\n" for line in matched), ""
            if cmd == "rm":
                paths = [a for a in args if not a.startswith("-")]
                if not paths:
                    return 1, "", "rm: missing operand\n"
                for p in paths:
                    try:
                        self.sandbox.delete(self._resolve(p))
                    except FileNotFoundError as exc:
                        if "-f" not in args:
                            return 1, "", f"rm: {exc}\n"
                return 0, "", ""
        except (SandboxPathError, FileNotFoundError, NotADirectoryError, ValueError) as exc:
            return 1, "", f"{cmd}: {exc}\n"
        return 1, "", f"{cmd}: internal error\n"

    def execute(self, command: str, *, timeout: float = 5.0) -> ShellResult:
        if self.sandbox.released:
            raise SandboxError(f"沙箱已释放：{self.sandbox.thread_id}")
        for bad in self.FORBIDDEN_TOKENS:
            if bad in command:
                raise ShellSecurityError(f"命令包含被禁止的 shell 元字符：{bad}")
        try:
            tokens = shlex.split(command, posix=True)
        except ValueError as exc:
            return ShellResult(command, 2, "", f"parse error: {exc}\n", self.cwd)
        if not tokens:
            return ShellResult(command, 0, "", "", self.cwd)

        # 支持 && 串联；手写拆分避免依赖 bash
        segments: list[list[str]] = [[]]
        for token in tokens:
            if token == "&&":
                segments.append([])
            else:
                segments[-1].append(token)

        stdout_parts: list[str] = []
        stderr_parts: list[str] = []
        exit_code = 0
        for seg in segments:
            if not seg:
                continue
            redirect = None
            append = False
            if ">>" in seg:
                idx = seg.index(">>")
                redirect = seg[idx + 1] if idx + 1 < len(seg) else None
                seg = seg[:idx]
                append = True
            elif ">" in seg:
                idx = seg.index(">")
                redirect = seg[idx + 1] if idx + 1 < len(seg) else None
                seg = seg[:idx]
            code, out, err = self._run_one(seg)
            if redirect and code == 0:
                target = self._resolve(redirect)
                old = self.sandbox.read_file(target) if (append and self.sandbox.exists(target)) else ""
                self.sandbox.write_file(target, old + out)
                out = ""
            stdout_parts.append(out)
            stderr_parts.append(err)
            exit_code = code
            if code != 0:
                break
        result = ShellResult(command, exit_code, "".join(stdout_parts), "".join(stderr_parts), self.cwd)
        self.sandbox.command_history.append(result.to_dict())
        return result


@dataclass
class SandboxLease:
    lease_id: str
    thread_id: str
    sandbox: VirtualSandbox
    refcount: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {"lease_id": self.lease_id, "thread_id": self.thread_id, "refcount": self.refcount}


class SandboxProvider(ABC):
    @abstractmethod
    def acquire(self, thread_id: str) -> SandboxLease:
        raise NotImplementedError

    @abstractmethod
    def get(self, thread_id: str) -> VirtualSandbox | None:
        raise NotImplementedError

    @abstractmethod
    def release(self, thread_id: str) -> None:
        raise NotImplementedError


class LocalVirtualSandboxProvider(SandboxProvider):
    """进程内沙箱池：按 thread_id 隔离，acquire/release 管理引用计数，限制最大活跃数。"""

    def __init__(
        self,
        *,
        max_active: int = 8,
        seed: Callable[[VirtualSandbox], None] | None = None,
        physical_base_root: str | None = None,
    ) -> None:
        self.max_active = max_active
        self.seed = seed
        self.physical_base_root = physical_base_root
        self._leases: dict[str, SandboxLease] = {}
        self._counter = 0
        self.acquire_log: list[dict[str, Any]] = []

    def acquire(self, thread_id: str) -> SandboxLease:
        existing = self._leases.get(thread_id)
        if existing is not None:
            existing.refcount += 1
            self.acquire_log.append({"thread_id": thread_id, "lease_id": existing.lease_id, "reused": True, "refcount": existing.refcount})
            return existing
        if len(self._leases) >= self.max_active:
            raise SandboxCapacityError(f"沙箱池已满：{len(self._leases)}/{self.max_active}")
        self._counter += 1
        physical = f"{self.physical_base_root}/{thread_id}/user-data" if self.physical_base_root else None
        sandbox = VirtualSandbox(thread_id, physical_base=physical)
        if self.seed is not None:
            self.seed(sandbox)
        lease = SandboxLease(lease_id=f"lease-{self._counter:04d}", thread_id=thread_id, sandbox=sandbox)
        self._leases[thread_id] = lease
        self.acquire_log.append({"thread_id": thread_id, "lease_id": lease.lease_id, "reused": False, "refcount": 1})
        return lease

    def get(self, thread_id: str) -> VirtualSandbox | None:
        lease = self._leases.get(thread_id)
        return lease.sandbox if lease else None

    def active_lease(self, thread_id: str) -> SandboxLease | None:
        return self._leases.get(thread_id)

    def release(self, thread_id: str) -> None:
        lease = self._leases.get(thread_id)
        if lease is None:
            return
        lease.refcount -= 1
        if lease.refcount <= 0:
            lease.sandbox.released = True
            del self._leases[thread_id]

    def stats(self) -> dict[str, Any]:
        return {
            "max_active": self.max_active,
            "active": len(self._leases),
            "leases": [self._leases[k].to_dict() for k in sorted(self._leases)],
            "acquire_log": list(self.acquire_log),
        }