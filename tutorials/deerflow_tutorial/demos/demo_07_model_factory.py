"""7. 模型工厂：注册、fallback 降级、错误可重试性与配置校验。

ModelRegistry 注册：主模型（retryable 限流错误）、成功 fallback、non-retryable 失败模型；
另挂一个指向未知模型的 fallback 与一个可疑凭据变量名用于 validate。
展示 FallbackChatModel.call 成功与 attempts、non-retryable 直接抛错、
validate 收集的错误与 resolve 解析结果。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import ModelError, ModelRegistry, ModelSpec, ScriptedChatModel


def main() -> None:
    registry = ModelRegistry()
    registry.register(
        ModelSpec(name="primary", provider="scripted", fallbacks=["fallback"]),
        factory=lambda s: ScriptedChatModel(
            name="primary",
            fail_with=ModelError("rate_limited", "主模型限流", retryable=True),
        ),
    )
    registry.register(
        ModelSpec(name="fallback", provider="scripted"),
        factory=lambda s: ScriptedChatModel(name="fallback", default_reply="fallback 应答"),
    )
    registry.register(
        ModelSpec(name="strict", provider="scripted"),
        factory=lambda s: ScriptedChatModel(
            name="strict",
            fail_with=ModelError("auth_failed", "凭据无效", retryable=False),
        ),
    )
    registry.register(
        ModelSpec(name="bad-fallback", provider="scripted", fallbacks=["ghost-model"])
    )
    registry.register(
        ModelSpec(name="openai-x", provider="openai", api_key_env="MY_SECRET_TOKEN")
    )

    stage("主模型可降级到 fallback")
    chain = registry.create("primary")
    reply = chain.call([], [])
    fallback_output = reply.content
    attempts = chain.attempts

    stage("non-retryable 错误直接抛出，不降级")
    strict = registry.create("strict")
    non_retryable_error: dict | None = None
    try:
        strict.call([], [])
    except ModelError as exc:
        non_retryable_error = exc.to_dict()

    stage("validate 收集未知 fallback 与可疑凭据变量名")
    validation_errors = registry.validate()

    resolved = {
        "explicit": registry.resolve("primary"),
        "default": registry.resolve(None, default="fallback"),
    }

    finish(
        "demo_07_model_factory",
        {
            "fallback_output": fallback_output,
            "attempts": attempts,
            "non_retryable_error": non_retryable_error,
            "validation_errors": validation_errors,
            "resolved": resolved,
        },
    )


if __name__ == "__main__":
    main()
