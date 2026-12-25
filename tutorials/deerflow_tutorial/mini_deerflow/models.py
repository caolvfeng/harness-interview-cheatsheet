"""模型层：ScriptedChatModel 与最小模型工厂 / fallback。

真实 DeerFlow 的 models/factory.py 负责解析 config.yaml、实例化不同 provider、
处理凭据与参数、并在 request_admission / fallbacks / response_errors 中做准入与降级。
离线教程不调用真实 API：用脚本化模型复刻"请求 -> 响应 -> 工具调用 -> 错误"契约。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from .messages import AIMessage, BaseMessage, ToolCall, estimate_tokens


class ModelError(RuntimeError):
    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": str(self), "retryable": self.retryable}


@dataclass
class ModelSpec:
    name: str
    provider: str = "scripted"
    model: str | None = None
    max_tokens: int = 4096
    supports_thinking: bool = False
    supports_vision: bool = False
    fallbacks: list[str] = field(default_factory=list)
    api_key_env: str | None = None
    temperature: float = 0.0

    def public_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "provider": self.provider,
            "model": self.model or self.name,
            "max_tokens": self.max_tokens,
            "supports_thinking": self.supports_thinking,
            "supports_vision": self.supports_vision,
            "fallbacks": list(self.fallbacks),
        }


ScriptedReply = AIMessage | dict[str, Any] | Callable[[list[BaseMessage], list[dict[str, Any]]], Any]


class ScriptedChatModel:
    """按脚本返回 AIMessage 的离线模型。

    支持三种脚本项：
    - AIMessage：直接返回（会 deepcopy，避免状态串扰）
    - dict：{"content": ..., "tool_calls": [{"id","name","args"}], "usage": {...}}
    - callable(messages, tools) -> 以上任意一种；用于动态检查上下文
    """

    def __init__(
        self,
        script: list[ScriptedReply] | None = None,
        *,
        name: str = "scripted-default",
        fail_with: ModelError | None = None,
        default_reply: str | None = None,
    ) -> None:
        self.name = name
        self.script = list(script or [])
        self.fail_with = fail_with
        self.default_reply = default_reply
        self.calls: list[dict[str, Any]] = []

    def _materialize(self, item: ScriptedReply, messages: list[BaseMessage], tools: list[dict[str, Any]]) -> AIMessage:
        if callable(item) and not isinstance(item, AIMessage):
            item = item(messages, tools)
        if isinstance(item, AIMessage):
            return copy.deepcopy(item)
        if isinstance(item, dict):
            calls = [
                ToolCall(id=c["id"], name=c["name"], args=dict(c.get("args") or {}))
                for c in item.get("tool_calls") or []
            ]
            return AIMessage(
                content=item.get("content", ""),
                name=self.name,
                tool_calls=calls,
                usage=dict(item.get("usage") or {}),
                finish_reason=item.get("finish_reason"),
            )
        raise TypeError(f"无法识别的 scripted reply：{type(item)!r}")

    def call(self, messages: list[BaseMessage], tools: list[dict[str, Any]] | None = None) -> AIMessage:
        tool_defs = list(tools or [])
        self.calls.append(
            {
                "model": self.name,
                "message_roles": [m.role for m in messages],
                "tool_names": [t.get("name") for t in tool_defs],
                "estimated_input_tokens": sum(estimate_tokens(m.content) for m in messages),
            }
        )
        if self.fail_with is not None:
            raise self.fail_with
        if self.script:
            item = self.script.pop(0)
            reply = self._materialize(item, messages, tool_defs)
        elif self.default_reply is not None:
            reply = AIMessage(content=self.default_reply, name=self.name, finish_reason="stop")
        else:
            raise ModelError("script_exhausted", f"模型 {self.name} 的脚本已耗尽", retryable=False)
        reply.name = reply.name or self.name
        reply.usage.setdefault("input_tokens", sum(estimate_tokens(m.content) for m in messages))
        reply.usage.setdefault("output_tokens", estimate_tokens(reply.content))
        reply.finish_reason = reply.finish_reason or ("tool_calls" if reply.tool_calls else "stop")
        return reply


class FallbackChatModel:
    """按顺序尝试主模型与 fallback；只对 retryable 错误降级。"""

    def __init__(self, name: str, candidates: list[Any]) -> None:
        self.name = name
        self.candidates = candidates
        self.attempts: list[dict[str, Any]] = []

    def call(self, messages: list[BaseMessage], tools: list[dict[str, Any]] | None = None) -> AIMessage:
        last_error: ModelError | None = None
        for idx, model in enumerate(self.candidates):
            try:
                reply = model.call(messages, tools)
                self.attempts.append({"model": getattr(model, "name", f"candidate-{idx}"), "ok": True})
                return reply
            except ModelError as exc:
                self.attempts.append(
                    {"model": getattr(model, "name", f"candidate-{idx}"), "ok": False, "code": exc.code}
                )
                last_error = exc
                if not exc.retryable:
                    raise
        if last_error is not None:
            raise last_error
        raise ModelError("no_candidates", "没有可用的模型候选")


class ModelRegistry:
    """最小模型工厂：名称解析、spec 校验、fallback 装配、调用计数。"""

    def __init__(self) -> None:
        self.specs: dict[str, ModelSpec] = {}
        self._factories: dict[str, Callable[[ModelSpec], Any]] = {}
        self._instances: dict[str, Any] = {}

    def register(self, spec: ModelSpec, factory: Callable[[ModelSpec], Any] | None = None) -> None:
        self.specs[spec.name] = spec
        if factory is not None:
            self._factories[spec.name] = factory

    def validate(self) -> list[str]:
        errors: list[str] = []
        for spec in self.specs.values():
            if spec.max_tokens <= 0:
                errors.append(f"{spec.name}: max_tokens 必须为正数")
            for fb in spec.fallbacks:
                if fb not in self.specs:
                    errors.append(f"{spec.name}: fallback 未注册 {fb}")
            if spec.api_key_env and spec.provider != "scripted":
                # 离线教程只检查命名约定，不读取真实密钥
                if not spec.api_key_env.startswith(("OPENAI_", "ANTHROPIC_", "DEEPSEEK_", "ARK_", "GEMINI_")):
                    errors.append(f"{spec.name}: 可疑的凭据环境变量名 {spec.api_key_env}")
        return errors

    def _build_chain(self, name: str, seen: set[str] | None = None) -> list[Any]:
        seen = seen or set()
        if name in seen:
            raise ValueError(f"fallback 形成环：{name}")
        seen.add(name)
        if name not in self.specs:
            raise KeyError(f"模型未注册：{name}")
        spec = self.specs[name]
        if name in self._instances:
            primary = self._instances[name]
        else:
            factory = self._factories.get(name, lambda s: ScriptedChatModel(name=s.name, default_reply=f"[{s.name}] ok"))
            primary = factory(spec)
            self._instances[name] = primary
        chain = [primary]
        for fb in spec.fallbacks:
            chain.extend(self._build_chain(fb, set(seen)))
        # 去重保持顺序
        unique: list[Any] = []
        for item in chain:
            if item not in unique:
                unique.append(item)
        return unique

    def create(self, name: str) -> Any:
        chain = self._build_chain(name)
        if len(chain) == 1:
            return chain[0]
        return FallbackChatModel(name, chain)

    def resolve(self, requested: str | None, default: str | None = None) -> str:
        if requested:
            if requested not in self.specs:
                raise KeyError(f"未知模型：{requested}")
            return requested
        if default:
            return default
        if not self.specs:
            raise KeyError("没有注册任何模型")
        return next(iter(self.specs))