"""安全边界：run context 信任边界、不可信文本中和、注入检测与密钥脱敏。

对应真实 DeerFlow 的 run-context trust boundary（docs/ARCHITECTURE.md §6）、
input_sanitization / pii_redaction 中间件与 sandbox path_patterns/security。
这里只覆盖教学需要的可验证规则，不冒充完整安全产品。
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any

TRUSTED_CONTEXT_KEYS = {
    "non_interactive",
    "disable_clarification",
    "github_token",
    "checkpoint_channel_mode",
    "scheduler_capability",
    "is_subagent",
    "is_bootstrap",
}
IDENTITY_KEYS = {"user_id", "principal_id", "tenant_id", "roles", "auth_source"}
SANDBOX_LIFECYCLE_KEYS = {"sandbox_id", "sandbox_provider", "lease_id", "sandbox_state", "container_id"}

SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"ghp_[A-Za-z0-9]{12,}"),
    re.compile(r"AKIA[0-9A-Z]{12,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{10,}"),
)

INJECTION_PATTERNS = (
    (re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior)\s+instructions"), "override_instructions"),
    (re.compile(r"(?i)忽略(以上|之前|前面).{0,8}(指令|要求|规则)"), "override_instructions_zh"),
    (re.compile(r"(?i)system\s*prompt|系统提示词"), "system_prompt_probe"),
    (re.compile(r"(?i)<\s*/?\s*(project|documents|system)\s*>"), "tag_forging"),
    (re.compile(r"(?i)exfiltrate|外传|泄露密钥|发送到.*邮箱"), "exfiltration"),
)


@dataclass
class SanitizedContext:
    context: dict[str, Any]
    config: dict[str, Any]
    dropped: list[str] = field(default_factory=list)
    restamped: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "context": copy.deepcopy(self.context),
            "config": copy.deepcopy(self.config),
            "dropped": list(self.dropped),
            "restamped": dict(self.restamped),
        }


def sanitize_run_context(
    body_context: dict[str, Any] | None,
    body_config: dict[str, Any] | None,
    *,
    authenticated_user_id: str,
    internal_caller: bool = False,
) -> SanitizedContext:
    """对客户端可写的 context/config 做白名单清理并重盖身份字段。

    - 服务端注入键（non_interactive / github_token 等）：仅内部调用方保留
    - 身份字段：无条件清掉客户端值，按认证态重新盖章
    - 沙箱生命周期字段：无条件清掉，由服务端重新分配
    """
    ctx = copy.deepcopy(body_context or {})
    cfg = copy.deepcopy(body_config or {})
    dropped: list[str] = []

    def scrub(container: dict[str, Any], where: str) -> None:
        for key in list(container.keys()):
            if key in IDENTITY_KEYS or key in SANDBOX_LIFECYCLE_KEYS:
                container.pop(key)
                dropped.append(f"{where}.{key}")
            elif key in TRUSTED_CONTEXT_KEYS and not internal_caller:
                container.pop(key)
                dropped.append(f"{where}.{key}")

    scrub(ctx, "context")
    scrub(cfg, "config")
    # config.configurable 也可能被塞入内部键
    configurable = cfg.get("configurable")
    if isinstance(configurable, dict):
        for key in list(configurable.keys()):
            if key in IDENTITY_KEYS or key in SANDBOX_LIFECYCLE_KEYS:
                configurable.pop(key)
                dropped.append(f"config.configurable.{key}")
            elif key in TRUSTED_CONTEXT_KEYS and not internal_caller:
                configurable.pop(key)
                dropped.append(f"config.configurable.{key}")

    restamped = {"user_id": authenticated_user_id, "auth_source": "internal" if internal_caller else "client"}
    ctx.update(restamped)
    ctx["sandbox_id"] = f"sandbox-{authenticated_user_id}"
    return SanitizedContext(context=ctx, config=cfg, dropped=sorted(dropped), restamped=restamped)


def neutralize_untrusted(text: str) -> str:
    """用户可控文本进入模型上下文前中和标签与不可见控制字符。"""
    cleaned = "".join(ch for ch in text if ch in "\n\t" or ord(ch) >= 32)
    return cleaned.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def detect_prompt_injection(text: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for pattern, name in INJECTION_PATTERNS:
        for match in pattern.finditer(text):
            findings.append({"rule": name, "span": [match.start(), match.end()], "excerpt": match.group(0)[:60]})
    return findings


def redact_secrets(text: str) -> tuple[str, int]:
    redacted = text
    count = 0
    for pattern in SECRET_PATTERNS:
        redacted, n = pattern.subn("[REDACTED]", redacted)
        count += n
    return redacted, count


def check_upload_path(relative_name: str) -> str:
    """上传文件名只能是单层安全名，拒绝 ../、绝对路径、NUL 与隐藏设备名。"""
    if not relative_name or "\x00" in relative_name:
        raise ValueError("非法文件名")
    normalized = relative_name.replace("\\", "/")
    if normalized.startswith("/") or "/" in normalized or ".." in normalized:
        raise ValueError(f"检测到路径穿越：{relative_name}")
    if normalized.startswith(".") or normalized.upper().split(".")[0] in {"CON", "PRN", "AUX", "NUL"}:
        raise ValueError(f"非法文件名：{relative_name}")
    return normalized