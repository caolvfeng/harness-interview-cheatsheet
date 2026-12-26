"""mini_weknora 错误体系。

真实源码锚点
------------
- Go 侧错误类型集中在 ``internal/types/errors.go`` 与 ``internal/errors/``，
  业务错误同时携带机器可读 code 与 HTTP 状态码；RBAC 拒绝见
  ``internal/middleware/rbac.go``（``rbac.access_denied`` 审计动作）。

mini 简化点
-----------
- 零第三方依赖：不引入 Go 风格的 error 链 / 包装，错误类型全部是 Python
  异常；code 与 status 固定可断言，供 290 条 unittest 做精确匹配。
- 错误消息文案固定（如 ``"permission denied: role viewer < required contributor"``），
  快照与断言都以文案为准，不得在运行时拼接变量导致漂移。
"""

from __future__ import annotations

from typing import Any, Dict


# 错误名 -> (数字码, 字符串码)。数字码对齐 Go 侧内部错误编号习惯，字符串码
# 用于日志 / 前端展示；mini 两侧都保留，方便讲义对照。
ERROR_CODES: Dict[str, tuple[int, str]] = {
    "WeKnoraError": (1000, "internal_error"),
    "NotFoundError": (1001, "not_found"),
    "PermissionDeniedError": (1002, "permission_denied"),
    "ValidationError": (1003, "validation_error"),
    "ConflictError": (1004, "conflict"),
    "QuotaError": (1005, "quota_exceeded"),
}


class WeKnoraError(Exception):
    """所有 mini_weknora 业务异常的基类。

    Attributes:
        message: 固定文案，可直接断言。
        code: 机器可读字符串码（见 ``ERROR_CODES``）。
        status: 对应的 HTTP 风格状态码。
        details: 附加结构化上下文（不参与消息文案）。
    """

    code: str = "internal_error"
    status: int = 500
    numeric: int = 1000

    def __init__(self, message: str, details: Dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details: Dict[str, Any] = dict(details or {})

    @property
    def code_tuple(self) -> tuple[int, str]:
        return self.numeric, self.code

    def __str__(self) -> str:  # pragma: no cover - 直接委托 message
        return self.message


class NotFoundError(WeKnoraError):
    """资源不存在；跨租户访问也统一抛这个，不泄漏目标是否存在。"""

    code = "not_found"
    status = 404
    numeric = 1001


class PermissionDeniedError(WeKnoraError):
    """RBAC 校验失败：角色等级不足、越权访问或只读资源被写入。"""

    code = "permission_denied"
    status = 403
    numeric = 1002


class ValidationError(WeKnoraError):
    """入参 / 配置 / 凭据 / 参数 schema 校验失败。"""

    code = "validation_error"
    status = 400
    numeric = 1003


class ConflictError(WeKnoraError):
    """资源状态冲突：重复键、版本冲突、并发修改等。"""

    code = "conflict"
    status = 409
    numeric = 1004


class QuotaError(WeKnoraError):
    """配额 / 限流：租户知识库数量、token 用量等超限。"""

    code = "quota_exceeded"
    status = 429
    numeric = 1005


def role_denied(actual: str, required: str) -> str:
    """生成固定格式的角色不足文案（供 rbac 模块复用）。"""
    return f"permission denied: role {actual} < required {required}"
