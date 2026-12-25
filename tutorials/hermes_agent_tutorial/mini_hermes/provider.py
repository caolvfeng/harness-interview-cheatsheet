"""mini_hermes.provider —— 三种 API 模式适配、provider 解析与回退链。

真实源码：agent/agent_init.py（_resolve_api_mode）、agent/provider_registry.py、agent/credential_pool/、
agent/codex_responses_adapter.py、agent/anthropic_adapter.py / anthropic_message_convert.py、agent/agent_init_fallback.py、
agent/auxiliary_fallback_recovery.py、hermes_cli/config_defaults.py（不存在 agent/runtime_provider.py；resolve_runtime_provider 是 mini 教学函数名）。
mini 版把“模式解析 → wire 转换 → 错误分类 → 凭据刷新 → 回退”压进一个文件，讲义第 8、9 章逐段讲。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from . import message as M

API_MODES = ("chat_completions", "codex_responses", "anthropic_messages")
DEFAULT_MODE = "chat_completions"


# ── 错误分类 ─────────────────────────────────────────────────────────────
class LLMError(Exception):
    kind = "error"


class RateLimitError(LLMError):
    kind = "rate_limit"


class ServerError(LLMError):
    kind = "server"


class AuthError(LLMError):
    kind = "auth"


_ERROR_TYPES = {"rate_limit": RateLimitError, "server": ServerError, "auth": AuthError}


# ── 统一响应 ─────────────────────────────────────────────────────────────
@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    reasoning: str = ""
    usage: dict[str, int] = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0})
    finish_reason: str = "stop"
    provider: str = ""

    def as_assistant_message(self) -> dict[str, Any]:
        return M.assistant(self.content or None, self.tool_calls or None, self.reasoning or None)


# ── 脚本化模型（确定性，可注入错误）──────────────────────────────────────
class ScriptedModel:
    """按脚本逐次返回响应；一个条目可以是 dict、可调用对象或 {"raise": "rate_limit"}。

    同一份脚本可以被不同 entry / 不同轮次消费，消费进度按实例保存。
    """

    def __init__(self, provider: str = "scripted", script: list[Any] | None = None, *, api_mode: str | None = None):
        self.provider = provider
        self.script: list[Any] = list(script or [])
        self.calls: list[dict[str, Any]] = []
        self.api_mode = api_mode or DEFAULT_MODE

    def push(self, *items: Any) -> "ScriptedModel":
        self.script.extend(items)
        return self

    def _next_item(self, request: dict[str, Any]) -> Any:
        if not self.script:
            raise RuntimeError(f"ScriptedModel({self.provider}) 脚本耗尽")
        item = self.script.pop(0)
        if callable(item):
            item = item(request)
        return item

    def complete(self, request: dict[str, Any]) -> LLMResponse:
        self.calls.append({"messages": request.get("messages", []), "api_mode": request.get("api_mode", self.api_mode)})
        item = self._next_item(request)
        if isinstance(item, dict) and item.get("raise"):
            raise _ERROR_TYPES[item["raise"]](item.get("message", item["raise"]))
        if isinstance(item, LLMResponse):
            item.provider = item.provider or self.provider
            return item
        usage = item.get("usage") or {"prompt_tokens": 100, "completion_tokens": 20}
        return LLMResponse(
            content=item.get("content", ""),
            tool_calls=list(item.get("tool_calls") or []),
            reasoning=item.get("reasoning", ""),
            usage=usage,
            finish_reason=item.get("finish_reason", "stop"),
            provider=item.get("provider", self.provider),
        )


# ── 三种 wire 格式适配 ───────────────────────────────────────────────────
def to_wire(mode: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """把内部 OpenAI 风格消息转成指定 API 模式的请求体（不含模型/凭据字段）。"""
    tools = tools or []
    if mode == "chat_completions":
        clean = []
        for m in messages:
            row = {k: v for k, v in m.items() if k in ("role", "content", "tool_calls", "tool_call_id", "name")}
            if row.get("role") == "assistant" and not row.get("tool_calls"):
                row.pop("tool_calls", None)
            clean.append(row)
        return {"messages": clean, "tools": [{"type": "function", "function": t} for t in tools]}

    if mode == "codex_responses":
        items: list[dict[str, Any]] = []
        for m in messages:
            role = m["role"]
            if role == "system":
                items.append({"role": "developer", "content": M.content_text(m)})
            elif role == "user":
                items.append({"role": "user", "content": [{"type": "input_text", "text": M.content_text(m)}]})
            elif role == "assistant":
                if M.content_text(m):
                    items.append({"role": "assistant", "content": [{"type": "output_text", "text": M.content_text(m)}]})
                for tc in m.get("tool_calls") or []:
                    items.append({
                        "type": "function_call", "call_id": tc["id"],
                        "name": tc["function"]["name"], "arguments": tc["function"]["arguments"],
                    })
            elif role == "tool":
                items.append({"type": "function_call_output", "call_id": m["tool_call_id"], "output": M.content_text(m)})
        return {"input": items, "tools": [{"type": "function", "name": t["name"], "parameters": t.get("parameters", {})} for t in tools]}

    if mode == "anthropic_messages":
        system_parts: list[str] = []
        msgs: list[dict[str, Any]] = []
        for m in messages:
            role = m["role"]
            if role == "system":
                system_parts.append(M.content_text(m))
                continue
            if role == "user":
                block = {"role": "user", "content": [{"type": "text", "text": M.content_text(m)}]}
            elif role == "assistant":
                blocks: list[dict[str, Any]] = []
                if M.content_text(m):
                    blocks.append({"type": "text", "text": M.content_text(m)})
                for tc in m.get("tool_calls") or []:
                    try:
                        payload = json.loads(tc["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        payload = {}
                    blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["function"]["name"], "input": payload})
                block = {"role": "assistant", "content": blocks}
            else:  # tool -> user 里的 tool_result 块，连续多条必须合并成一条 user
                tblock = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": M.content_text(m)}]}
                if msgs and msgs[-1]["role"] == "user" and any(b.get("type") == "tool_result" for b in msgs[-1]["content"]):
                    msgs[-1]["content"].extend(tblock["content"])
                else:
                    msgs.append(tblock)
                continue
            msgs.append(block)
        wire = {"system": "\n\n".join(system_parts), "messages": msgs}
        if tools:
            wire["tools"] = [{"name": t["name"], "description": t.get("description", ""), "input_schema": t.get("parameters", {})} for t in tools]
        return wire

    raise ValueError(f"未知 api_mode: {mode}")


def from_wire(mode: str, wire: dict[str, Any]) -> LLMResponse:
    """把三种 wire 响应还原成统一 LLMResponse。"""
    if mode == "chat_completions":
        choice = (wire.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        usage = wire.get("usage") or {}
        return LLMResponse(
            content=msg.get("content") or "",
            tool_calls=list(msg.get("tool_calls") or []),
            reasoning=msg.get("reasoning_content") or msg.get("reasoning") or "",
            usage={"prompt_tokens": usage.get("prompt_tokens", 0), "completion_tokens": usage.get("completion_tokens", 0)},
            finish_reason=choice.get("finish_reason", "stop"),
            provider=wire.get("provider", ""),
        )
    if mode == "codex_responses":
        text_parts, calls, reasoning = [], [], []
        for item in wire.get("output") or []:
            itype = item.get("type")
            if itype == "message":
                for c in item.get("content") or []:
                    if c.get("type") == "output_text":
                        text_parts.append(c.get("text", ""))
            elif itype == "function_call":
                calls.append(M.tool_call(item.get("call_id") or item.get("id", ""), item.get("name", ""), item.get("arguments", "{}")))
            elif itype == "reasoning":
                for s in item.get("summary") or []:
                    reasoning.append(s.get("text", ""))
        usage = wire.get("usage") or {}
        return LLMResponse(
            content="".join(text_parts), tool_calls=calls, reasoning="\n".join(reasoning),
            usage={"prompt_tokens": usage.get("input_tokens", 0), "completion_tokens": usage.get("output_tokens", 0)},
            finish_reason="tool_calls" if calls else "stop", provider=wire.get("provider", ""),
        )
    if mode == "anthropic_messages":
        text_parts, calls, reasoning = [], [], []
        for block in wire.get("content") or []:
            if block.get("type") == "text":
                text_parts.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                calls.append(M.tool_call(block.get("id", ""), block.get("name", ""), block.get("input") or {}))
            elif block.get("type") == "thinking":
                reasoning.append(block.get("thinking", ""))
        usage = wire.get("usage") or {}
        return LLMResponse(
            content="".join(text_parts), tool_calls=calls, reasoning="\n".join(reasoning),
            usage={"prompt_tokens": usage.get("input_tokens", 0), "completion_tokens": usage.get("output_tokens", 0)},
            finish_reason=wire.get("stop_reason", "end_turn"), provider=wire.get("provider", ""),
        )
    raise ValueError(f"未知 api_mode: {mode}")


# ── 模式解析：显式参数 → provider 检测 → base_url 启发式 → 默认 ─────────
PROVIDER_API_MODES = {
    "openai-codex": "codex_responses",
    "codex": "codex_responses",
    "anthropic": "anthropic_messages",
    "claude": "anthropic_messages",
    "openrouter": "chat_completions",
    "nous": "chat_completions",
    "openai": "chat_completions",
    "ollama": "chat_completions",
    "deepseek": "chat_completions",
    "google": "chat_completions",
}


def resolve_api_mode(
    explicit: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> tuple[str, str]:
    """返回 (api_mode, 依据)。真实工程里这条四级阶梯在 agent/agent_init.py 的 _resolve_api_mode()。"""
    if explicit:
        if explicit not in API_MODES:
            raise ValueError(f"不支持的 api_mode: {explicit}")
        return explicit, "explicit"
    key = (provider or "").strip().lower()
    if key in PROVIDER_API_MODES:
        return PROVIDER_API_MODES[key], "provider"
    url = (base_url or "").lower()
    if "api.anthropic.com" in url:
        return "anthropic_messages", "base_url"
    if "chatgpt.com/backend-api/codex" in url or "/codex/responses" in url or url.endswith("/responses"):
        return "codex_responses", "base_url"
    if url:
        return "chat_completions", "default"
    return DEFAULT_MODE, "default"


# ── 凭据池与 runtime provider ────────────────────────────────────────────
@dataclass
class Credential:
    key: str
    label: str = ""
    status: str = "active"


class CredentialPool:
    """同 provider 多把 key 的轮换池：401/403 时 refresh() 轮换到下一把。"""

    def __init__(self, keys: list[str], label: str = ""):
        self.credentials = [Credential(k, f"{label}#{i + 1}") for i, k in enumerate(keys)]
        self.index = 0
        self.refreshes = 0

    def current(self) -> Credential:
        return self.credentials[self.index]

    def refresh(self) -> Credential | None:
        for step in range(1, len(self.credentials) + 1):
            idx = (self.index + step) % len(self.credentials)
            if self.credentials[idx].status == "active":
                self.credentials[self.index].status = "expired"
                self.index = idx
                self.refreshes += 1
                return self.current()
        return None


@dataclass
class RuntimeProvider:
    name: str
    model: str
    base_url: str = ""
    api_mode: str = DEFAULT_MODE
    mode_basis: str = "default"
    pool: CredentialPool | None = None
    model_impl: Any = None  # ScriptedModel 或真实客户端

    def credential_label(self) -> str:
        return self.pool.current().label if self.pool else "-"

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        request = {"api_mode": self.api_mode, "model": self.model, "messages": to_wire(self.api_mode, messages, tools)}
        response = self.model_impl.complete(request)
        response.provider = self.name
        return response


def resolve_runtime_provider(
    name: str,
    model: str,
    *,
    base_url: str = "",
    explicit_mode: str | None = None,
    keys: list[str] | None = None,
    model_impl: Any = None,
) -> RuntimeProvider:
    """所有入口（CLI / Gateway / ACP / Cron / 子代理）共用的运行期解析。"""
    mode, basis = resolve_api_mode(explicit_mode, name, model, base_url)
    pool = CredentialPool(keys or [f"{name}-key-1"], name) if keys is not None else None
    return RuntimeProvider(name=name, model=model, base_url=base_url, api_mode=mode, mode_basis=basis, pool=pool, model_impl=model_impl)


# ── 回退链 ───────────────────────────────────────────────────────────────
class FallbackChain:
    """主模型 429/5xx/401/403 时按 fallback_providers 顺序切换；401/403 先刷新凭据再切换。

    真实工程对“主对话 / 视觉 / 压缩 / 标题生成”各有独立回退链（第 9 章），这里只实现主对话链。
    """

    def __init__(self, primary: RuntimeProvider, fallbacks: list[RuntimeProvider] | None = None):
        self.providers = [primary] + list(fallbacks or [])
        self.attempts: list[dict[str, Any]] = []
        self.switches = 0
        self.active_index = 0

    @property
    def final_provider(self) -> str:
        return self.providers[self.active_index].name

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        idx = self.active_index
        while idx < len(self.providers):
            prov = self.providers[idx]
            for attempt in range(2):  # 每个 provider 最多一次“刷新凭据后重试”
                try:
                    resp = prov.complete(messages, tools)
                    if idx != self.active_index:
                        self.switches += 1
                        self.active_index = idx
                    self.attempts.append({"provider": prov.name, "outcome": "ok", "credential": prov.credential_label()})
                    return resp
                except AuthError as exc:
                    refreshed = prov.pool.refresh() if prov.pool else None
                    self.attempts.append({
                        "provider": prov.name, "outcome": "auth", "credential": prov.credential_label(),
                        "refreshed": refreshed is not None, "error": str(exc) or "auth",
                    })
                    if refreshed is None:
                        break  # 无可用凭据 → 切换下一个 provider
                    continue  # 刷新成功 → 同一 provider 再试一次
                except (RateLimitError, ServerError) as exc:
                    self.attempts.append({"provider": prov.name, "outcome": exc.kind, "error": str(exc) or exc.kind})
                    break
            idx += 1
        raise LLMError("所有 provider 都失败：回退链耗尽")