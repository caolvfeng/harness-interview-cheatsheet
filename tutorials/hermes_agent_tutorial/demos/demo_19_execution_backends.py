#!/usr/bin/env python3
"""demo_19_execution_backends.py —— 第 19 章：终端工具与可插拔执行后端，输出截断。

对应章节：第 19 章（终端工具与七种执行后端）。
真实源码：tools/terminal_tool.py、terminal_backends/（local.py、docker.py、ssh.py、daytona.py、modal.py、
vercel_sandbox.py、singularity 相关）。
mini_hermes 模块：execution.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes.execution import BACKENDS, FakeContainerBackend, LocalBackend, TerminalTool

work = fresh_dir("demo_19_execution_backends")

section("1. 后端清单：真实工程七种后端，mini 版替身覆盖 local 与容器")
kv("BACKENDS", dumps(BACKENDS))

section("2. 容器替身：固定 /workspace，白名单透传环境变量")
fake = FakeContainerBackend(workspace="/workspace", env_passthrough=("HERMES_ENV", "TZ"))
for cmd in ("pwd", "ls", "cat /etc/os-release", "echo $HERMES_ENV", "python --version"):
    res = fake.run(cmd, env={"HERMES_ENV": "prod", "TZ": "Asia/Shanghai", "SECRET": "x"})
    kv(cmd, dumps({"exit": res.exit_code, "stdout": res.stdout.strip(), "stderr": res.stderr,
                   "env_keys": res.env_keys}))
kv("被丢弃的环境变量", fake.invocations[-1]["dropped"])

section("3. 编排层 TerminalTool：选后端 → 执行 → 截断 → 记录")
tool = TerminalTool(
    backends={"local": LocalBackend(work), "docker": FakeContainerBackend()},
    max_output_chars=60,
)
r1 = tool.run("echo 线束 BOM 成本明细 " * 6, env_type="docker")
kv("容器回声 exit", r1.exit_code)
kv("截断标记", r1.truncated)
kv("stdout 首尾", r1.stdout[:30] + " ... " + r1.stdout[-15:])

r2 = tool.run("echo local-ok", env_type="local")
kv("本地后端 exit", r2.exit_code)
kv("本地后端 stdout", r2.stdout.strip())
kv("本地后端隔离", tool.backends["local"].isolated)
kv("容器后端隔离", tool.backends["docker"].isolated)

section("4. 未配置后端：返回 127，不抛异常")
r3 = tool.run("echo nope", env_type="ssh")
kv("未配置后端 exit", r3.exit_code)
kv("stderr", r3.stderr)

section("5. 执行日志：每次调用留痕，便于排障与回放")
kv("process_log", dumps(tool.process_log))

section("结论")
kv("一句话", "terminal 工具按 env_type 选择后端，local 无隔离靠审批与工具策略兜底，容器后端固定工作目录并只透传白名单环境变量；超长输出在编排层截断并留执行日志")
