"""应用配置：用纯 dataclass 表达 config.yaml 的关键段落，便于离线校验与快照。"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from .approvals import ApprovalPolicy
from .context import ContextBudget
from .models import ModelSpec
from .sandbox import DEFAULT_CWD
from .subagents import SubagentBudget


@dataclass
class SandboxConfig:
    provider: str = "local-virtual"
    max_active: int = 4
    workspace_path: str = f"{DEFAULT_CWD}"
    read_only_skills: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "max_active": self.max_active,
            "workspace_path": self.workspace_path,
            "read_only_skills": self.read_only_skills,
        }


@dataclass
class GatewayConfig:
    host: str = "127.0.0.1"
    port: int = 8001
    public_port: int = 2026
    auth_required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "port": self.port,
            "public_port": self.public_port,
            "auth_required": self.auth_required,
        }


@dataclass
class AppConfig:
    models: list[ModelSpec] = field(default_factory=list)
    default_model: str = "local-scripted"
    sandbox: SandboxConfig = field(default_factory=SandboxConfig)
    context: ContextBudget = field(default_factory=ContextBudget)
    subagents: SubagentBudget = field(default_factory=SubagentBudget)
    approvals: ApprovalPolicy = field(default_factory=ApprovalPolicy)
    gateway: GatewayConfig = field(default_factory=GatewayConfig)
    features: dict[str, bool] = field(default_factory=lambda: {"plan_mode": True, "memory": True, "mcp": True})
    recursion_limit: int = 12

    @classmethod
    def default(cls) -> "AppConfig":
        return cls(
            models=[
                ModelSpec(name="local-scripted", provider="scripted", model="scripted-mini", max_tokens=4096),
                ModelSpec(
                    name="local-fallback",
                    provider="scripted",
                    model="scripted-mini",
                    max_tokens=2048,
                    fallbacks=["local-scripted"],
                ),
            ],
            default_model="local-scripted",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "models": [m.public_dict() for m in self.models],
            "default_model": self.default_model,
            "sandbox": self.sandbox.to_dict(),
            "context": self.context.to_dict(),
            "subagents": self.subagents.to_dict(),
            "approvals": {
                "always_require": sorted(self.approvals.always_require),
                "require_shell_rm": self.approvals.require_shell_rm,
                "max_pending": self.approvals.max_pending,
            },
            "gateway": self.gateway.to_dict(),
            "features": copy.deepcopy(self.features),
            "recursion_limit": self.recursion_limit,
        }

    def validate(self) -> list[str]:
        errors: list[str] = []
        model_names = {m.name for m in self.models}
        if self.default_model not in model_names:
            errors.append(f"default_model 未在 models 中：{self.default_model}")
        if self.sandbox.max_active <= 0:
            errors.append("sandbox.max_active 必须为正")
        if self.context.max_tokens < 100:
            errors.append("context.max_tokens 过小")
        if self.subagents.max_concurrent <= 0 or self.subagents.max_total <= 0:
            errors.append("subagents 并发/总数必须为正")
        if self.gateway.host not in ("127.0.0.1", "localhost", "::1"):
            errors.append("gateway.host 默认必须是回环地址；对外暴露需显式配置 ingress")
        for model in self.models:
            if model.max_tokens <= 0:
                errors.append(f"model {model.name} max_tokens 非法")
            for fb in model.fallbacks:
                if fb not in model_names:
                    errors.append(f"model {model.name} fallback 未注册：{fb}")
        return errors