"""mini_hermes.execution —— 终端工具与可插拔执行后端（local + 假容器），输出截断。

真实源码：tools/terminal_tool.py（编排七种后端）、terminal_backends/（local.py、docker.py、ssh.py、
daytona.py、modal.py、vercel_sandbox.py、singularity 等）、tools/environments/、process_registry.py、
tools/env_passthrough.py。讲义第 19、20 章逐段讲。
"""
from __future__ import annotations

import os
import shlex
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BACKENDS = ("local", "docker", "ssh", "daytona", "modal", "singularity", "vercel_sandbox")


@dataclass
class ExecResult:
    command: str
    backend: str
    exit_code: int
    stdout: str
    stderr: str = ""
    cwd: str = ""
    duration_ms: int = 0
    truncated: bool = False
    env_keys: list[str] = field(default_factory=list)

    def one_line(self) -> str:
        out = self.stdout.strip().replace("\n", " | ")[:80]
        return f"[{self.backend}] exit={self.exit_code} cwd={self.cwd} out={out!r}"


class ExecutionBackend(ABC):
    name: str = "base"
    isolated: bool = False

    @abstractmethod
    def run(self, command: str, *, cwd: str | None = None, env: dict[str, str] | None = None, timeout: float = 10.0) -> ExecResult: ...

    def describe(self) -> dict[str, Any]:
        return {"name": self.name, "isolated": self.isolated}


class LocalBackend(ExecutionBackend):
    """直接在本机 shell 里跑；没有隔离，安全完全靠审批 + 工具策略（第 19、25 章）。"""

    name = "local"
    isolated = False

    def __init__(self, default_cwd: Path | str | None = None):
        self.default_cwd = Path(default_cwd) if default_cwd else Path.cwd()

    def run(self, command: str, *, cwd: str | None = None, env: dict[str, str] | None = None, timeout: float = 10.0) -> ExecResult:
        workdir = Path(cwd) if cwd else self.default_cwd
        merged = {**os.environ, **(env or {})}
        start = time.perf_counter()
        try:
            proc = subprocess.run(command, shell=True, cwd=str(workdir), env=merged, capture_output=True, text=True, timeout=timeout)
            code, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired:
            code, out, err = 124, "", "timeout"
        ms = int((time.perf_counter() - start) * 1000)
        return ExecResult(command=command, backend=self.name, exit_code=code, stdout=out, stderr=err,
                          cwd=str(workdir), duration_ms=ms, env_keys=sorted((env or {}).keys()))


class FakeContainerBackend(ExecutionBackend):
    """容器后端的确定性替身：固定 /workspace、只透传白名单环境变量、支持 4 条内建命令。"""

    name = "docker"
    isolated = True

    def __init__(self, *, workspace: str = "/workspace", env_passthrough: tuple[str, ...] = ("HERMES_ENV", "TZ"),
                 mounts: list[tuple[str, str]] | None = None):
        self.workspace = workspace
        self.env_passthrough = env_passthrough
        self.mounts = mounts or [("host:/data", "/workspace/data")]
        self.invocations: list[dict[str, Any]] = []

    def run(self, command: str, *, cwd: str | None = None, env: dict[str, str] | None = None, timeout: float = 10.0) -> ExecResult:
        passed = {k: v for k, v in (env or {}).items() if k in self.env_passthrough}
        dropped = sorted(set((env or {})) - set(passed))
        tokens = shlex.split(command)
        workdir = cwd or self.workspace
        out, err, code = "", "", 0
        if not tokens:
            code, err = 2, "empty command"
        elif tokens[0] == "pwd":
            out = workdir + "\n"
        elif tokens[0] == "echo":
            text = " ".join(tokens[1:])
            for k, v in passed.items():
                text = text.replace("$" + k, v).replace("${" + k + "}", v)
            out = text + "\n"
        elif tokens[0] == "ls":
            out = "data\n"
        elif tokens[0] == "cat" and len(tokens) > 1 and tokens[1] == "/etc/os-release":
            out = 'NAME="Hermes Fake Container"\n'
        else:
            code, err = 127, f"fake-container: command not found: {tokens[0]}"
        self.invocations.append({"command": command, "cwd": workdir, "passed": sorted(passed), "dropped": dropped})
        return ExecResult(command=command, backend=self.name, exit_code=code, stdout=out, stderr=err,
                          cwd=workdir, duration_ms=1, env_keys=sorted(passed))


class TerminalTool:
    """`terminal` 工具的编排层：选后端 → 执行 → 截断 → 记录。"""

    def __init__(self, backends: dict[str, ExecutionBackend] | None = None, *, max_output_chars: int = 2000):
        self.backends: dict[str, ExecutionBackend] = backends or {"local": LocalBackend()}
        self.max_output_chars = max_output_chars
        self.process_log: list[dict[str, Any]] = []

    def _truncate(self, text: str) -> tuple[str, bool]:
        if len(text) <= self.max_output_chars:
            return text, False
        head = int(self.max_output_chars * 0.6)
        tail = self.max_output_chars - head - 40
        marker = f"\n… [truncated {len(text) - head - tail} chars] …\n"
        return text[:head] + marker + text[-tail:], True

    def run(self, command: str, *, env_type: str = "local", cwd: str | None = None,
            env: dict[str, str] | None = None, timeout: float = 10.0) -> ExecResult:
        if env_type not in self.backends:
            return ExecResult(command=command, backend=env_type, exit_code=127, stdout="",
                              stderr=f"未配置后端 {env_type}")
        res = self.backends[env_type].run(command, cwd=cwd, env=env, timeout=timeout)
        res.stdout, cut = self._truncate(res.stdout)
        res.truncated = res.truncated or cut
        self.process_log.append({"command": command, "backend": env_type, "exit_code": res.exit_code, "truncated": res.truncated})
        return res