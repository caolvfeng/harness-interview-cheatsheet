# -*- coding: utf-8 -*-
"""第 20 章 多租户与 RBAC —— 租户四级角色 40/30/20/10、组织三级 3/2/1、
跨租户隔离（NotFoundError 不泄漏存在性）、权限不足拒绝。

真实锚点：
- 租户四级角色与层级：``internal/types/tenant_member.go#L18-L48``；
- 组织三角色：``internal/types/organization.go#L11-L36``；
- 访问层错误三件套：``internal/application/access/knowledgebase.go#L13-L19``；
- 403 与 404 区分：``internal/middleware/rbac.go#L18-L33``；
- 知识库共享取最低：``internal/application/access/kb_shares.go``。
mini 模块：mini_weknora/{rbac,store,errors}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    ORG_ROLE_LEVEL,
    TENANT_ROLE_LEVEL,
    AccessContext,
    NotFoundError,
    PermissionDeniedError,
    can_access_kb,
    has_org_permission,
    has_tenant_permission,
    require_tenant_role,
)


def main() -> None:
    fx = S.make_store()
    kb = S.make_kb(fx.store, fx.tenant_a.id, "受控知识库", creator_id=fx.contributor.id)

    print(S.section("20.1 角色等级表（租户四级 / 组织三级）"))
    print(S.kv("tenant_levels", TENANT_ROLE_LEVEL))
    print(S.kv("org_levels", ORG_ROLE_LEVEL))

    print(S.section("20.2 各角色对自有知识库的访问判定"))
    contexts = {
        "owner": AccessContext(fx.owner.id, fx.tenant_a.id, "owner", "admin"),
        "admin": AccessContext(fx.admin.id, fx.tenant_a.id, "admin", "editor"),
        "contributor": AccessContext(fx.contributor.id, fx.tenant_a.id, "contributor", "editor"),
        "viewer": AccessContext(fx.viewer.id, fx.tenant_a.id, "viewer", "viewer"),
    }
    for name, ctx in contexts.items():
        print(S.kv(name, {"can_access": can_access_kb(ctx, kb),
                          "tenant_level": TENANT_ROLE_LEVEL[ctx.tenant_role],
                          "org_level": ORG_ROLE_LEVEL[ctx.org_role]}))

    print(S.section("20.3 角色等级比较与强校验"))
    print(S.kv("admin_ge_contributor", has_tenant_permission("admin", "contributor")))
    print(S.kv("viewer_ge_contributor", has_tenant_permission("viewer", "contributor")))
    try:
        require_tenant_role(contexts["viewer"], "contributor")
    except PermissionDeniedError as exc:
        print(S.kv("denied", {"message": str(exc)}))
    print(S.kv("org_editor_ge_viewer", has_org_permission("editor", "viewer")))

    print(S.section("20.4 跨租户隔离：访问他租户资源返回 NotFoundError"))
    try:
        fx.store.get_kb(fx.tenant_b.id, kb.id)
    except NotFoundError as exc:
        print(S.kv("cross_tenant_kb", {"type": type(exc).__name__, "message": str(exc)}))
    try:
        fx.store.get_member(fx.tenant_b.id, fx.contributor.id)
    except NotFoundError as exc:
        print(S.kv("cross_tenant_member", {"type": type(exc).__name__, "message": str(exc)}))

    print(S.section("20.5 共享知识库：contributor 可访问被共享对象"))
    fx.store.share_kb(fx.tenant_a.id, kb.id, fx.viewer.id)
    shared_ctx = AccessContext(fx.viewer.id, fx.tenant_a.id, "viewer", "viewer")
    print(S.kv("viewer_after_share", can_access_kb(shared_ctx, kb)))


if __name__ == "__main__":
    main()
