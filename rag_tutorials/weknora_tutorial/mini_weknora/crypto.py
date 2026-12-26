"""凭据封装、密钥校验、掩码与授权签名。

真实源码锚点
------------
- 密钥读取：``internal/utils/crypto.go#L26-L51``（``SYSTEM_AES_KEY`` 环境变量，
  接受原始 32 字节 / 64 hex / base64 四种形式，解码后必须恰好 32 字节）。
- 封装格式：``internal/utils/crypto.go#L18`` 前缀 ``enc:v1:``，
  ``sealAESGCM``（``crypto.go#L62-L90``）用 AES-256-GCM，随机 nonce 前置，
  GCM tag 随密文一起 base64url 编码。
- 凭据落库：``internal/application/service/credential/vault.go#L90-L106``。

mini 简化点（重要）
------------------
- **mini 不实现 AES-256-GCM**。教学封装使用 HMAC-SHA256 + SHA256 计数器模式
  （keystream = SHA256(key || counter) 取异或流），tag = HMAC-SHA256(key, n||ct||aad)。
  对外契约保持一致：32 字节密钥、随机 nonce、独立 tag、AAD 校验、tag 失败拒绝。
- 它仅用于讲清「信封封装：nonce + ciphertext + authentication tag + AAD」的结构，
  **不具备真实 AES-GCM 的安全性**，不得用于生产。
- 掩码规则真实侧未定位到统一实现函数（待核），mini 采用常见的前后各留 4 位惯例。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from typing import Any, Dict, Optional

from .errors import ValidationError

SYSTEM_KEY_BYTES = 32
ENCRYPTED_PREFIX = "enc:v1:"


def _sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def validate_system_key(hex_or_b64: str) -> bytes:
    """把 ``SYSTEM_AES_KEY`` 解码为恰好 32 字节的密钥。

    支持顺序与真实侧一致：原始 32 字节字符串 → 64 hex → 标准/原始/URL base64。
    任何形式都解码不到 32 字节时抛 :class:`ValidationError`。
    """
    if hex_or_b64 is None:
        raise ValidationError("system key is empty")
    raw = str(hex_or_b64)
    if len(raw) == SYSTEM_KEY_BYTES:
        return raw.encode("utf-8")
    if len(raw) == 64 and re.fullmatch(r"[0-9a-fA-F]{64}", raw):
        try:
            decoded = bytes.fromhex(raw)
        except ValueError as exc:
            raise ValidationError(f"system key hex decode failed: {exc}") from exc
        if len(decoded) == SYSTEM_KEY_BYTES:
            return decoded
    for decoder in (
        base64.b64decode,
        base64.b64decode,
        base64.urlsafe_b64decode,
        base64.urlsafe_b64decode,
    ):
        try:
            decoded = decoder(raw)
            if len(decoded) == SYSTEM_KEY_BYTES:
                return decoded
        except ValueError:
            continue
    raise ValidationError(
        "system key must decode to 32 bytes (raw / 64 hex / base64), "
        f"got {len(raw)} chars"
    )


class CredentialBox:
    """教学版 AEAD 封装盒（非真实 AES-GCM，见模块 docstring）。

    seal 返回 dict：``n``（nonce hex）、``ct``（密文 hex）、``tag``（tag hex）。
    aad 参与 tag 计算但不进入密文；open 时 aad 不匹配则 tag 校验失败。
    """

    def __init__(self, key: bytes | str) -> None:
        if isinstance(key, str):
            key = validate_system_key(key)
        if len(key) != SYSTEM_KEY_BYTES:
            raise ValidationError(
                f"key must be {SYSTEM_KEY_BYTES} bytes, got {len(key)}"
            )
        self._key = key
        self._counter = 0

    # -- 教学 keystream -----------------------------------------------------
    def _next_nonce(self) -> bytes:
        self._counter += 1
        nonce = hmac.new(self._key, b"nonce" + self._counter.to_bytes(8, "big"), hashlib.sha256).digest()[:12]
        return nonce

    def _keystream(self, nonce: bytes, length: int) -> bytes:
        out = bytearray()
        counter = 0
        while len(out) < length:
            block = _sha256(self._key + nonce + counter.to_bytes(4, "big"))
            out.extend(block)
            counter += 1
        return bytes(out[:length])

    def _tag(self, nonce: bytes, ct: bytes, aad: bytes) -> bytes:
        return hmac.new(self._key, b"tag" + nonce + ct + aad, hashlib.sha256).digest()[:16]

    # -- 公开 API -----------------------------------------------------------
    def seal(self, plaintext: str, aad: bytes = b"") -> Dict[str, str]:
        if plaintext == "":
            return {"n": "", "ct": "", "tag": ""}
        nonce = self._next_nonce()
        pt = plaintext.encode("utf-8")
        ks = self._keystream(nonce, len(pt))
        ct = bytes(a ^ b for a, b in zip(pt, ks))
        tag = self._tag(nonce, ct, aad)
        return {
            "n": nonce.hex(),
            "ct": ct.hex(),
            "tag": tag.hex(),
        }

    def open(self, token: Dict[str, str], aad: bytes = b"") -> str:
        if not token or token.get("ct") == "":
            return ""
        try:
            nonce = bytes.fromhex(token["n"])
            ct = bytes.fromhex(token["ct"])
            expected = bytes.fromhex(token["tag"])
        except (KeyError, ValueError) as exc:
            raise ValidationError(f"malformed credential token: {exc}") from exc
        actual = self._tag(nonce, ct, aad)
        if not hmac.compare_digest(actual, expected):
            raise ValidationError("credential tag verification failed: wrong key or aad")
        ks = self._keystream(nonce, len(ct))
        pt = bytes(a ^ b for a, b in zip(ct, ks))
        return pt.decode("utf-8")


def mask(secret: str) -> str:
    """掩码展示：长度 ≥8 留前 4 + 星 + 后 4；5–7 位只留后 4；≤4 位全星。

    真实侧统一 mask 函数未定位（待核），此为 mini 教学惯例。
    """
    if secret is None:
        return ""
    s = str(secret)
    if len(s) >= 8:
        return f"{s[:4]}****{s[-4:]}"
    if len(s) >= 5:
        return f"****{s[-4:]}"
    return "*" * len(s)


def sign_grant(payload: str, key: bytes | str) -> str:
    """生成授权签名（HMAC-SHA256，base64url），对齐 agent grant 锚点：
    ``internal/types/agent_grant.go``。"""
    if isinstance(key, str):
        key = validate_system_key(key)
    mac = hmac.new(key, payload.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).rstrip(b"=").decode("ascii")


def verify_grant(token: str, payload: str, key: bytes | str) -> bool:
    """校验授权签名；常量时间比较。"""
    if isinstance(key, str):
        key = validate_system_key(key)
    expected = sign_grant(payload, key)
    return hmac.compare_digest(expected, token or "")
