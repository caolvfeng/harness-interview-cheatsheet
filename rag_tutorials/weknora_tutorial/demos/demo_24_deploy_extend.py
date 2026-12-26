# -*- coding: utf-8 -*-
"""第 24 章 部署与扩展 —— 可替换组件注册表（模型/向量库/对象存储/解析/分块）、
Compose 服务清单常量、版本锁定与迁移版本。

真实锚点：
- 引擎工厂按类型构造检索引擎：``internal/container/engine_factory.go``；
- 容器装配各服务依赖：``internal/container/container.go``；
- 自有镜像版本由 WEKNORA_VERSION 控制：``.env.example#L32-L34``；
- 迁移 148 个 up/down 对：``migrations/versioned/``；
- Helm chart 版本：``helm/Chart.yaml``（version 0.1.2 / appVersion v0.9.3）。
mini 模块：mini_weknora/{catalog,index,embedding}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import ModelRegistry, HashEmbedding, ScriptedChatModel


def main() -> None:
    print(S.section("24.1 可替换组件（注册表/工厂装配，真实锚点）"))
    components = [
        {"component": "解析 DocReader", "swap": "grpc/http 连接，外部解析服务", "anchor": "config.go#L150-L154"},
        {"component": "分块策略", "swap": "fixed/heading/parent_child/faq/table 可配置", "anchor": "chunker.py"},
        {"component": "Embedding 模型", "swap": "provider 目录注册，可换模型", "anchor": "catalog.py"},
        {"component": "向量引擎", "swap": "mini 内存索引；真实侧 11 种引擎可选", "anchor": "engine_factory.go"},
        {"component": "对象存储", "swap": "本地/S3/OSS 等 8 种", "anchor": "internal/objectstore"},
        {"component": "网页搜索", "swap": "16 种搜索源可插拔", "anchor": "internal/websearch"},
    ]
    for row in components:
        print(S.kv("row", row))

    print(S.section("24.2 注册表装配：换 Embedding/对话模型不改检索链路"))
    registry = ModelRegistry()
    registry.register("embedding", "hash-v1", "builtin", "hash-v1", HashEmbedding())
    registry.register("chat", "scripted-v1", "builtin", "scripted-v1", ScriptedChatModel("alt", "备选模型"))
    names = sorted(e["name"] for e in registry.list("embedding") + registry.list("chat"))
    print(S.kv("registered", {"names": names}))
    alt_embedder = registry.get("embedding", "hash-v1")
    print(S.kv("embedder_dim", len(alt_embedder.embed("测试"))))

    print(S.section("24.3 Compose 部署清单（实测常量，来自 docker-compose.yml）"))
    print(S.kv("services", 24))
    print(S.kv("volumes", 16))
    print(S.kv("networks", 2))
    print(S.kv("note", "frontend/app/sandbox/docreader/mcp + 一批基础设施；dev 文件只起基础设施"))

    print(S.section("24.4 版本锁定与迁移"))
    print(S.kv("WEKNORA_VERSION", "latest（固定版本填带 v 前缀的 git tag，如 v0.7.0）"))
    print(S.kv("helm_chart", {"version": "0.1.2", "appVersion": "v0.9.3", "kubeVersion": ">=1.25.0-0"}))
    print(S.kv("migrations", {"up": 148, "down": 148, "dir": "migrations/versioned/"}))
    print(S.kv("sandbox_defaults", {"docker_enabled": False, "allow_private_endpoints": False, "container_limit": 16}))

    print(S.section("24.5 部署形态与扩展口径"))
    deploy = [
        {"form": "Compose", "scope": "单机/私有云", "anchor": "docker-compose.yml"},
        {"form": "Helm chart", "scope": "K8s", "anchor": "helm/Chart.yaml"},
        {"form": "Wails 桌面端", "scope": "离线附加形态", "anchor": "cmd/desktop/wails.json"},
    ]
    for row in deploy:
        print(S.kv("form", row))
    print(S.kv("note", "组件经注册表/工厂装配；替换模型/向量库/存储不改检索链路，见 engine_factory.go"))


if __name__ == "__main__":
    main()
