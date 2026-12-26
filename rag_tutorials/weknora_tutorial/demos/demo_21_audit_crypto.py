# -*- coding: utf-8 -*-
"""第 21 章 审计与凭据 —— 审计日志落库、系统密钥 32 字节校验、AEAD 封装/解封、
掩码展示、授权签名与校验。

真实锚点：
- 审计动作命名空间：``internal/types/audit_log.go#L7-L25``；
- 密钥解析三种形态必须 32 字节：``internal/utils/crypto.go#L32-L56``；
- 封装前缀 enc:v1: 与 GCM 格式：``internal/utils/crypto.go#L16-L17``；
- 掩码占位口径：``internal/types/secret.go#L13-L25``；
- Agent grant 签名：``internal/types/agent_grant.go``。
mini 模块：mini_weknora/{governance,crypto}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    AuditLogger,
    CredentialBox,
    ValidationError,
    mask,
    sign_grant,
    validate_system_key,
    verify_grant,
)


def main() -> None:
    fx = S.make_store()

    print(S.section("21.1 审计日志：只追加，按租户读取"))
    audit = AuditLogger()
    audit.log(fx.tenant_a.id, fx.contributor.id, "kb.created", fx.kb.id if hasattr(fx, "kb") else "kb-1")
    audit.log(fx.tenant_a.id, fx.viewer.id, "rbac.access_denied", "kb-1", result="denied")
    audit.log(fx.tenant_b.id, fx.owner.id, "tenant.settings", fx.tenant_b.id)
    records = audit.list(fx.tenant_a.id)
    print(S.kv("audit_records", [
        {"id": r.id, "actor": r.actor, "action": r.action, "resource": r.resource, "result": r.result}
        for r in records
    ]))

    print(S.section("21.2 系统密钥校验（raw / 64 hex / base64 → 恰好 32 字节）"))
    key_hex = "0" * 64
    key = validate_system_key(key_hex)
    print(S.kv("key_bytes", len(key)))
    try:
        validate_system_key("too-short-key")
    except ValidationError as exc:
        print(S.kv("bad_key", {"message": str(exc)}))

    print(S.section("21.3 AEAD 封装：seal → open（AAD 参与校验）"))
    box = CredentialBox(key)
    secret = "sk-1234567890abcdef"
    token = box.seal(secret, aad=b"tenant-a")
    print(S.kv("sealed", {"n": token["n"], "ct": token["ct"], "tag": token["tag"]}))
    opened = box.open(token, aad=b"tenant-a")
    print(S.kv("roundtrip", opened == secret))
    try:
        box.open(token, aad=b"tenant-b")
    except ValidationError as exc:
        print(S.kv("wrong_aad", {"message": str(exc)}))

    print(S.section("21.4 掩码展示"))
    print(S.kv("mask_long", mask(secret)))
    print(S.kv("mask_short", mask("abc")))

    print(S.section("21.5 授权签名 HMAC-SHA256"))
    grant = sign_grant("agent-1:kb-1", key)
    print(S.kv("grant", grant))
    print(S.kv("verify_ok", verify_grant(grant, "agent-1:kb-1", key)))
    print(S.kv("verify_tampered", verify_grant(grant, "agent-2:kb-1", key)))


if __name__ == "__main__":
    main()
