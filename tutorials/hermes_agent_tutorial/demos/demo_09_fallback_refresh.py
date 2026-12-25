#!/usr/bin/env python3
"""demo_09_fallback_refresh.py —— 第 9 章：provider 回退链、凭据轮换与错误分类。

对应章节：第 9 章（主对话回退链：限流 / 服务端错误切换，401/403 先刷新凭据再切换）。
真实源码：agent/agent_init_fallback.py / auxiliary_fallback_recovery.py、agent/credential_pool/、
agent/provider_registry.py、hermes_cli/config_defaults.py。
mini_hermes 模块：provider.py（FallbackChain、CredentialPool、错误类型）。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import ScriptedModel
from mini_hermes.provider import (AuthError, LLMError, RateLimitError, ServerError, FallbackChain,
                                 resolve_runtime_provider)

work = fresh_dir("demo_09_fallback_refresh")
messages = [{"role": "user", "content": "汇总本周成本"}]

section("1. 主模型限流（429）→ 按顺序切到备用 provider 成功")
primary_impl = ScriptedModel("primary", [{"raise": "rate_limit", "message": "429 限流"}])
fallback_impl = ScriptedModel("fallback", [{"content": "备用模型答复"}])
primary = resolve_runtime_provider("primary", "p-1", keys=["pk-1"], model_impl=primary_impl)
fallback = resolve_runtime_provider("fallback", "f-1", keys=["fk-1"], model_impl=fallback_impl)
chain = FallbackChain(primary, [fallback])
resp = chain.complete(messages, [])
kv("最终答复", resp.content)
kv("最终 provider", chain.final_provider)
kv("切换次数", chain.switches)
kv("尝试记录", dumps(chain.attempts))

section("2. 鉴权失败（401）：先在凭据池轮换一把 key，同 provider 再试一次")
auth_impl = ScriptedModel("auth", [
    {"raise": "auth", "message": "401 凭据过期"},
    {"content": "刷新后成功的答复"},
])
auth_prov = resolve_runtime_provider("auth", "a-1", keys=["key-one", "key-two"], model_impl=auth_impl)
chain2 = FallbackChain(auth_prov)
resp2 = chain2.complete(messages, [])
kv("最终答复", resp2.content)
kv("最终 provider", chain2.final_provider)
kv("尝试记录", dumps(chain2.attempts))
kv("当前凭据标签", auth_prov.credential_label())

section("3. 全部失败：主模型服务端错误，备用模型也限流，回退链耗尽抛 LLMError")
p1 = resolve_runtime_provider("down-primary", "d-1", model_impl=ScriptedModel(
    "x", [{"raise": "server", "message": "503 不可用"}]))
p2 = resolve_runtime_provider("down-fallback", "d-2", model_impl=ScriptedModel(
    "y", [{"raise": "rate_limit", "message": "429 限流"}]))
chain3 = FallbackChain(p1, [p2])
caught = None
try:
    chain3.complete(messages, [])
except LLMError as exc:
    caught = f"{type(exc).__name__}: {exc}"
kv("捕获异常", caught)
kv("尝试记录", dumps(chain3.attempts))
kv("尝试次数", len(chain3.attempts))

section("4. 错误分类：rate_limit / server / auth 三类各自决定是否切换")
kv("三类 kind", dumps({"rate_limit": RateLimitError.kind, "server": ServerError.kind, "auth": AuthError.kind}))

section("结论")
kv("一句话", "回退链按 provider 顺序尝试：限流与服务端错误直接切下一个，鉴权失败先轮换凭据同 provider 重试一次；所有 provider 都失败才抛出统一 LLMError，尝试过程逐条留痕便于观测")
