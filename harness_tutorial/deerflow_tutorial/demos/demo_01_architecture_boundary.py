"""1. 服务拓扑与 Harness/App 单向边界。

演示四层服务拓扑（Nginx / Gateway / Frontend / Provisioner）与路由前缀划分；
用依赖边列表模拟 Harness 内部模块与 App 层的单向依赖，断言禁止 deerflow -> app 的反向依赖；
最后用 AppConfig.default().validate() 展示默认配置合法、绑定非回环 host 时校验报错。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import AppConfig


def main() -> None:
    stage("服务拓扑与路由表")
    topology = {
        "nginx": {"port": 2026, "role": "静态前端与 TLS 终止，对外入口"},
        "gateway": {"port": 8001, "role": "后端 API 网关，Harness 统一入口"},
        "frontend": {"port": 3000, "role": "Web 前端 SPA"},
        "provisioner": {"port": 8002, "role": "沙箱与技能供给服务"},
    }
    routes = [
        {"prefix": "/api/langgraph/*", "target": "gateway:8001", "note": "状态图与流式端点"},
        {"prefix": "/api/*", "target": "gateway:8001", "note": "线程、run、记忆等业务 API"},
        {"prefix": "/*", "target": "frontend:3000", "note": "前端静态资源兜底"},
    ]

    stage("Harness/App 单向依赖检查")
    dependency_edges = [
        ("app", "gateway"),
        ("gateway", "runtime"),
        ("runtime", "tools"),
        ("gateway", "memory"),
        ("runtime", "sandbox"),
    ]
    boundary_ok = not any(src == "deerflow" and dst == "app" for src, dst in dependency_edges)

    stage("AppConfig 默认配置校验与非法 host")
    default = AppConfig.default()
    default_errors = default.validate()

    illegal = AppConfig.default()
    illegal.gateway.host = "0.0.0.0"
    illegal_errors = illegal.validate()

    finish(
        "demo_01_architecture_boundary",
        {
            "topology": topology,
            "routes": routes,
            "dependency_edges": [{"src": src, "dst": dst} for src, dst in dependency_edges],
            "boundary_ok": boundary_ok,
            "config_errors": illegal_errors,
            "default_errors": default_errors,
            "default_config": default.to_dict(),
        },
    )


if __name__ == "__main__":
    main()
