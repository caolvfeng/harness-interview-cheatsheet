# -*- coding: utf-8 -*-
"""第 17 章 沙箱执行 —— local/docker/e2b/cube 四种后端接口、命令白名单、网络策略、
超时配置；非 local 后端为声明式占位。

真实锚点：
- 后端类型常量：``internal/sandbox/sandbox.go#L15-L38``；
- 出向策略 AllowPrivate 口径：``internal/sandbox/url_guard.go#L43-L53``；
- 脚本静态校验：``internal/sandbox/validator.go#L11-L24``；
- host 后端平台限制：``internal/localsandbox/backend_other.go#L1-L13``。
mini 模块：mini_weknora/agent.py（Sandbox）、security.py（check_command）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import SANDBOX_BACKENDS, Sandbox, ValidationError, check_command


def main() -> None:
    print(S.section("17.1 支持的沙箱后端"))
    print(S.kv("backends", list(SANDBOX_BACKENDS)))

    print(S.section("17.2 local 后端：白名单命令执行"))
    local = Sandbox(backend="local", allowlist=("echo", "ls", "cat"), timeout=5.0, network="deny")
    print(S.kv("echo", local.run("echo hello policy")))
    print(S.kv("ls", local.run("ls")))
    print(S.kv("cat", local.run("cat policy.md")))

    print(S.section("17.3 非 local 后端：声明式占位（不真实执行）"))
    for backend in ("docker", "e2b", "cube"):
        sb = Sandbox(backend=backend, allowlist=("echo",), network="deny")
        print(S.kv(backend, sb.run("echo placeholder")))

    print(S.section("17.4 沙箱配置快照（后端 / 白名单 / 超时 / 网络）"))
    print(S.kv("config", {"backend": local.backend, "allowlist": local.allowlist,
                         "timeout": local.timeout, "network": "deny"}))

    print(S.section("17.5 白名单校验：越权命令拒绝"))
    try:
        check_command("rm -rf /", ("echo", "ls"))
    except ValidationError as exc:
        print(S.kv("blocked", {"command": "rm -rf /", "message": str(exc)}))
    try:
        check_command("curl http://internal/secret", ("echo", "ls"))
    except ValidationError as exc:
        print(S.kv("blocked", {"command": "curl http://internal/secret", "message": str(exc)}))

    print(S.section("17.6 后端与网络策略边界"))
    try:
        Sandbox(backend="unknown-backend")
    except ValidationError as exc:
        print(S.kv("bad_backend", {"message": str(exc)}))
    try:
        Sandbox(backend="local", network="allow")
    except ValidationError as exc:
        print(S.kv("network_policy", {"message": str(exc)}))
    print(S.kv("note", "mini 沙箱固定 network=deny；真实侧私网放宽需显式 opt-in，见 url_guard.go"))


if __name__ == "__main__":
    main()
