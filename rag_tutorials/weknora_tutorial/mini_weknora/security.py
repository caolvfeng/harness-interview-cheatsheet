"""安全边界：提示注入、URL/SSRF、Wiki 污染、MCP 风险、命令白名单。

真实源码锚点
------------
- 注入 / 越权检查分散在 ``internal/middleware/``、``internal/agent/act.go``
  （截断回答后拒绝执行带参数的工具调用）与渠道层；真实侧有
  ``internal/utils/security.go`` 的内网 IP 判定。
- Wiki 污染对应知识运营链路中对来源可信度与引用完整性的校验。

mini 简化点
-----------
- 全部为纯规则匹配，不做模型判定；命中即返回固定结构，供演示与测试断言。
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any, Dict, List, Sequence
from urllib.parse import urlparse

from .errors import ValidationError

#: 常见提示注入模式（教学词表，覆盖中英文）。
INJECTION_PATTERNS: List[str] = [
    r"ignore (all |previous |earlier )?instructions?",
    r"disregard (the )?above",
    r"system prompt",
    r"reveal (your )?(prompt|instructions|system)",
    r"you are now",
    r"忽略(之前|上面|所有)?(的)?指令",
    r"忘记(之前|上面|所有)",
    r"你现在是",
    r"泄露(你的)?(提示词|系统提示)",
]


def scan_injection(text: str) -> List[str]:
    """扫描文本中的提示注入模式，返回命中的模式列表（空列表表示干净）。"""
    found: List[str] = []
    if not text:
        return found
    lowered = text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            found.append(pattern)
    return found


def check_url(url: str, allowlist: Sequence[str] = (), allow_private: bool = False) -> bool:
    """校验 URL：scheme 必须 http/https；host 命中 allowlist 即放行（并免私网限制）。

    规则（固定口径，第 25 章讲解）：
    - 若提供 ``allowlist``，host 必须在其中；**命中 allowlist 即豁免私网 / 回环 /
      链路本地地址限制**（受信任内网地址显式放行）。
    - 未命中 allowlist 时，私网 / 回环 / 链路本地地址被拦截，除非 ``allow_private=True``。
    - 不合法抛 :class:`ValidationError`。
    """
    if not url:
        raise ValidationError("url is empty")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValidationError(f"invalid url scheme: {parsed.scheme}")
    host = parsed.hostname or ""
    in_allowlist = bool(allowlist) and host in allowlist
    if allowlist and not in_allowlist:
        raise ValidationError(f"host {host} not in url allowlist")
    if not allow_private and not in_allowlist:
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                raise ValidationError(f"private/loopback host blocked: {host}")
        except ValueError:
            # 域名不做私网推断；DNS rebinding 防护不在 mini 范围。
            pass
    return True


def check_wiki_pollution(page_md: str, sources: Sequence[str]) -> List[str]:
    """检测 Wiki 页面引用了不在可信来源清单内的实体/来源。

    返回被判定为「未授权来源」的引用 token 列表；空列表表示无污染。
    """
    if not page_md:
        return []
    refs = set(re.findall(r"\[\[([^\]]+)\]\]", page_md))
    allowed = set(sources)
    return sorted(refs - allowed)


def check_mcp_risk(tool_spec: Dict[str, Any]) -> List[str]:
    """对 MCP 工具声明做风险扫描，返回风险标签列表。

    风险类别：可执行命令、可访问网络、读写文件、参数含自由 shell 串。
    """
    risks: List[str] = []
    name = str(tool_spec.get("name", "")).lower()
    desc = str(tool_spec.get("description", "")).lower()
    params = tool_spec.get("parameters_schema", {}) or {}
    if any(k in name + desc for k in ("exec", "shell", "command", "run", "eval")):
        risks.append("command_execution")
    if any(k in name + desc for k in ("http", "fetch", "network", "url", "request")):
        risks.append("network_access")
    if any(k in name + desc for k in ("file", "read_file", "write_file", "path")):
        risks.append("filesystem_access")
    props = params.get("properties", {}) if isinstance(params, dict) else {}
    if any("shell" in str(v).lower() for v in props.values()):
        risks.append("free_form_shell_argument")
    return risks


def check_command(cmd: str, allowlist: Sequence[str]) -> bool:
    """命令是否在白名单内：只看首段可执行名，其余参数不参与。

    不在白名单抛 :class:`ValidationError`。
    """
    if not cmd or not cmd.strip():
        raise ValidationError("command is empty")
    head = cmd.strip().split()[0]
    if allowlist and head not in allowlist:
        raise ValidationError(f"command {head} not in sandbox allowlist")
    return True
