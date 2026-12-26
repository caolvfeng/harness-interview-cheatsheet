"""多租户 RBAC：四级租户角色 + 三级组织角色 + 知识库访问判定。

真实源码锚点
------------
- 租户角色与等级：``internal/types/tenant_member.go#L21-L32`` 角色字符串；
  ``#L38-L42`` 等级 owner=40 / admin=30 / contributor=20 / viewer=10。
- 组织角色与等级：``internal/types/organization.go#L13-L18`` admin/editor/viewer；
  ``#L34-L36`` 等级 3 / 2 / 1。
- 知识库自有判定：``internal/types/knowledgebase.go`` 的 ``CreatorID`` 字段
  （Contributor 可编辑自己创建的 KB）；中间件见 ``internal/middleware/rbac.go``。

mini 简化点
-----------
- 不实现数据库查询与中间件链；权限判定是纯函数。
- 访问判定规则：owner/admin 全量；contributor 可访问自有 KB 或被共享 KB；
  viewer 对可访问 KB 只读。
"""

from __future__ import annotations

from dataclasses import dataclass

from .entities import KnowledgeBase, TenantMember, User
from .errors import PermissionDeniedError, role_denied

#: 租户角色等级表（数值越大权限越高）。
TENANT_ROLE_LEVEL: dict[str, int] = {
    "owner": 40,
    "admin": 30,
    "contributor": 20,
    "viewer": 10,
}

#: 组织角色等级表。
ORG_ROLE_LEVEL: dict[str, int] = {
    "admin": 3,
    "editor": 2,
    "viewer": 1,
}


def has_tenant_permission(actual: str, required: str) -> bool:
    """actual 角色等级是否达到 required。"""
    return TENANT_ROLE_LEVEL.get(actual, 0) >= TENANT_ROLE_LEVEL.get(required, 0)


def has_org_permission(actual: str, required: str) -> bool:
    """组织角色等级比较。"""
    return ORG_ROLE_LEVEL.get(actual, 0) >= ORG_ROLE_LEVEL.get(required, 0)


@dataclass
class AccessContext:
    """一次请求的访问上下文：用户、成员关系、组织角色。"""

    user_id: str
    tenant_id: str
    tenant_role: str = "viewer"
    org_role: str = "viewer"

    @classmethod
    def from_member(cls, user: User, member: TenantMember) -> "AccessContext":
        return cls(
            user_id=user.id,
            tenant_id=member.tenant_id,
            tenant_role=member.role,
            org_role=user.org_role,
        )


def require_tenant_role(ctx: AccessContext, required: str) -> None:
    """租户角色不足时抛 :class:`PermissionDeniedError`，文案固定。"""
    if not has_tenant_permission(ctx.tenant_role, required):
        raise PermissionDeniedError(role_denied(ctx.tenant_role, required))


def can_access_kb(ctx: AccessContext, kb: KnowledgeBase) -> bool:
    """判定上下文能否访问知识库。

    规则：
    - owner / admin：全量可访问；
    - contributor：KB 创建人是本人，或 KB 共享给本人；
    - viewer：仅在上述可访问集合内只读（本函数只判可访问，不判读写）。
    """
    if ctx.tenant_role in ("owner", "admin"):
        return True
    if ctx.user_id == kb.creator_id:
        return True
    if ctx.user_id in kb.shared_with:
        return True
    return False


def require_kb_access(ctx: AccessContext, kb: KnowledgeBase, write: bool = False) -> None:
    """访问知识库的强校验；write=True 时 viewer 不可写。"""
    if not can_access_kb(ctx, kb):
        raise PermissionDeniedError(
            f"permission denied: user {ctx.user_id} cannot access kb {kb.id}"
        )
    if write and ctx.tenant_role == "viewer":
        raise PermissionDeniedError(
            f"permission denied: role viewer is read-only on kb {kb.id}"
        )
