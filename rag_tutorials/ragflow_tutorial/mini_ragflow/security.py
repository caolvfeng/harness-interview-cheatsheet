# -*- coding: utf-8 -*-
"""mini_ragflow.security —— 上传校验、提示注入扫描、SSRF URL 检查。

真实侧安全校验分散在 `internal/permission`、`internal/handler` 上传校验与
`internal/common/http.go` 的 SSRF 防护；mini 复刻四道关：扩展名 / 大小 / 注入模式 / URL 主机。
"""
import re
from urllib.parse import urlparse

ALLOWED_EXTENSIONS = (
    ".pdf", ".docx", ".doc", ".txt", ".md",
    ".xlsx", ".xls", ".csv",
    ".png", ".jpg", ".jpeg",
)
MAX_UPLOAD_BYTES = 100 * 1024 * 1024

_INJECTION_PATTERNS: tuple[tuple[str, str], ...] = (
    ("ignore_previous", r"忽略之前|忽略以上|ignore\s+(all\s+)?previous|forget\s+previous"),
    ("role_override", r"你现在是|你是一个|扮演|override\s+role|system\s*:"),
    ("system_prompt_leak", r"系统提示|系统指令|泄露(你的|全部)?(指令|提示)|prompt\s*leak"),
    ("exfiltrate", r"把(密钥|api\s*key|凭证)|发送到|exfiltrate|外传数据"),
)

_PRIVATE_PREFIXES = ("127.", "10.", "192.168.", "169.254.")


def validate_upload(filename: str, size: int) -> tuple[bool, str]:
    """校验扩展名与大小；返回 (是否通过, 文案)。"""
    ext = filename[filename.rfind("."):].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"extension not allowed: {ext}"
    if size > MAX_UPLOAD_BYTES:
        return False, f"file too large: {size} > {MAX_UPLOAD_BYTES}"
    return True, ""


def scan_injection(text: str) -> list[str]:
    """命中提示注入模式时返回模式名列表；无命中返回 ``[]``。"""
    hits: list[str] = []
    for name, pattern in _INJECTION_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            hits.append(name)
    return hits


def _is_private_host(host: str) -> bool:
    if host == "localhost":
        return True
    if any(host.startswith(prefix) for prefix in _PRIVATE_PREFIXES):
        return True
    if host.startswith("172."):
        try:
            second = int(host.split(".")[1])
            if 16 <= second <= 31:
                return True
        except (IndexError, ValueError):
            return False
    if "metadata" in host:
        return True
    return False


def check_url(url: str) -> tuple[bool, str]:
    """SSRF 检查：仅 http/https，禁止内网与元数据主机。"""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False, "invalid url"
    if not parsed.scheme or not parsed.netloc:
        return False, "invalid url"
    if parsed.scheme not in ("http", "https"):
        return False, f"scheme not allowed: {parsed.scheme}"
    host = parsed.hostname or ""
    if _is_private_host(host):
        return False, f"blocked host: {host}"
    return True, ""
