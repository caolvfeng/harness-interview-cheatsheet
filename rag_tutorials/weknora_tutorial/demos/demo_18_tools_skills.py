# -*- coding: utf-8 -*-
"""第 18 章 工具与技能 —— ToolRegistry 注册与参数 schema 校验、审批闸门（HITL）、
技能来源（zip/git/clawhub）。

真实锚点：
- 可勾选工具目录 19 个：``internal/agent/tools/definitions.go#L122-L178``；
- 审批 Gate 超时与 fail-close：``internal/agent/approval/gate.go#L174-L189``；
- 审批决策结构：``internal/agent/approval/gate.go#L34-L56``；
- 技能来源接口：``internal/agent/skills/source.go#L11-L17``；
- 技能元数据约束：``internal/agent/skills/skill.go#L13-L25``。
mini 模块：mini_weknora/agent.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    SKILL_SOURCES,
    ApprovalGate,
    SkillCatalog,
    Tool,
    ToolRegistry,
    ValidationError,
)


def main() -> None:
    registry = ToolRegistry()
    registry.register(Tool(
        "kb_search", "检索知识库",
        {"properties": {"query": {"type": "string"}}, "required": ["query"]},
        lambda query: f"命中：{query}",
    ))
    registry.register(Tool(
        "create_ticket", "创建工单（需审批）",
        {"properties": {"title": {"type": "string"}, "priority": {"type": "number"}},
         "required": ["title"]},
        lambda title, priority=1: f"工单 {title} 优先级 {priority}",
        requires_approval=True,
    ))

    print(S.section("18.1 工具目录与 schema"))
    print(S.kv("specs", registry.list_specs()))

    print(S.section("18.2 schema 校验：缺必填 / 类型错误"))
    try:
        registry.call("kb_search", {})
    except ValidationError as exc:
        print(S.kv("missing_arg", {"message": str(exc)}))
    try:
        registry.call("create_ticket", {"title": "报销", "priority": "high"})
    except ValidationError as exc:
        print(S.kv("bad_type", {"message": str(exc)}))

    print(S.section("18.3 审批闸门：挂起 → 批准 / 拒绝"))
    gate = ApprovalGate()
    approval_id = gate.request("create_ticket", {"title": "紧急采购"})
    print(S.kv("pending", {"approval_id": approval_id, "state": gate.state(approval_id)}))
    gate.approve(approval_id)
    print(S.kv("after_approve", gate.state(approval_id)))

    rejected_id = gate.request("create_ticket", {"title": "外协合同"})
    gate.reject(rejected_id)
    print(S.kv("after_reject", gate.state(rejected_id)))

    print(S.section("18.4 技能目录与来源约束"))
    skills = SkillCatalog()
    for source in SKILL_SOURCES:
        skills.install(source, f"skill-from-{source}")
    print(S.kv("sources", list(SKILL_SOURCES)))
    print(S.kv("installed", skills.list()))
    try:
        skills.install("docker-image", "bad-source-skill")
    except ValidationError as exc:
        print(S.kv("bad_source", {"message": str(exc)}))


if __name__ == "__main__":
    main()
