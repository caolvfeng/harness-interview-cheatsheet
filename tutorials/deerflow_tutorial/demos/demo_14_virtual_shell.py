#!/usr/bin/env python3
"""demo_14 虚拟 shell：受限命令集、重定向、串联、历史记录与安全边界。

VirtualShell 在内存文件系统上执行白名单命令；含 ; | 等元字符直接抛 ShellSecurityError；
越界路径与未知命令分别以退出码 1 / 127 体现；每条成功执行的命令进入 command_history。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.sandbox import VirtualSandbox, VirtualShell, ShellSecurityError


def main() -> None:
    sandbox = VirtualSandbox("thread-shell")
    shell = VirtualShell(sandbox)
    commands: list[dict] = []

    def run(cmd: str) -> None:
        result = shell.execute(cmd)
        commands.append(
            {
                "cmd": result.command,
                "exit_code": result.exit_code,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        )

    stage("1. 写文件 / 回读 / 列目录 / 检索 / 字节统计")
    run("echo hello > note.txt")
    run("cat note.txt")
    run("ls")
    run("grep hello note.txt")
    run("wc -c note.txt")

    stage("2. 目录串联：mkdir -p、write、cat 与 cd/pwd")
    run("mkdir -p sub && write sub/a.txt hi && cat sub/a.txt")
    run("cd sub && pwd")

    stage("3. 安全边界：shell 元字符触发 ShellSecurityError")
    security_error = None
    try:
        shell.execute("echo a; echo b")
    except ShellSecurityError as exc:
        security_error = {"type": "ShellSecurityError", "message": str(exc)}

    stage("4. 越界路径读取失败；未知命令退出码 127")
    run("cat ../../etc/passwd")
    run("frobnicate payload")

    history_count = len(sandbox.command_history)
    last_history = sandbox.command_history[-1] if sandbox.command_history else None

    finish(
        "demo_14_virtual_shell",
        {
            "commands": commands,
            "security_error": security_error,
            "history_count": history_count,
            "last_history": last_history,
        },
    )


if __name__ == "__main__":
    main()
