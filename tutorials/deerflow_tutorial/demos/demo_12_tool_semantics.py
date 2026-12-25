#!/usr/bin/env python3
"""demo_12 工具执行语义：参数校验、错误包装、回执幂等与审批边界。

覆盖：必填缺失 / 类型错误 / 额外字段 / 除零 / 未知工具 / 同 call_id 重复调用幂等 /
requires_approval 未批准被拒，且同一 call_id 后续补 approved 也不能绕过首次回执。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.tools import Tool, ToolRegistry, calculator_tool, echo_tool


def main() -> None:
    registry = ToolRegistry()
    registry.register(echo_tool())
    registry.register(calculator_tool())

    approved_tool = Tool(
        name="dangerous_write",
        description="需要人工批准的写操作演示工具",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
        handler=lambda args, ctx: f"written:{args['path']}",
        source="configured",
        requires_approval=True,
    )
    registry.register(approved_tool)

    cases: list[dict] = []

    def record(name: str, result) -> None:
        cases.append(
            {
                "name": name,
                "ok": result.ok,
                "error_code": (result.error or {}).get("code"),
                "content": result.content,
            }
        )

    stage("1. 参数缺失必填字段 -> invalid_arguments")
    record("missing_required", registry.invoke("echo", {}))

    stage("2. 类型错误（number 传入字符串） -> invalid_arguments")
    record(
        "type_mismatch",
        registry.invoke("calculator", {"a": "x", "b": 1, "op": "add"}),
    )

    stage("3. 额外字段（additionalProperties=false） -> invalid_arguments")
    record("extra_field", registry.invoke("echo", {"text": "hi", "extra": 1}))

    stage("4. calculator 除零 -> division_by_zero")
    record(
        "division_by_zero",
        registry.invoke("calculator", {"a": 1, "b": 0, "op": "div"}),
    )

    stage("5. 未知工具 -> tool_not_found")
    record("unknown_tool", registry.invoke("no_such_tool", {"x": 1}))

    stage("6. 同 call_id 重复调用：第二次命中幂等回执，参数变更不生效")
    first = registry.invoke("echo", {"text": "first"}, call_id="idem-1")
    second = registry.invoke("echo", {"text": "changed"}, call_id="idem-1")
    record("idempotent_first", first)
    record("idempotent_repeat", second)

    stage("7. requires_approval：未批准被拒；同 call_id 补 approved 仍命中首次拒绝回执")
    denied = registry.invoke(
        "dangerous_write", {"path": "/mnt/user-data/workspace/a.txt"}, call_id="apr-1"
    )
    approved_retry = registry.invoke(
        "dangerous_write",
        {"path": "/mnt/user-data/workspace/a.txt"},
        call_id="apr-1",
        approval="approved",
    )
    record("approval_denied_first", denied)
    record("approval_retry_with_approval", approved_retry)
    # 审批拒绝与参数校验失败一样写入 receipts：同 call_id 重试直接返回首次拒绝回执，
    # 不会被后续补上的 approval="approved" 绕过。审批通过应使用新的 call_id。
    approval_denial_cached = (not denied.ok) and (not approved_retry.ok)

    finish(
        "demo_12_tool_semantics",
        {
            "cases": cases,
            "call_log": registry.call_log,
            "receipt_ids": sorted(registry.receipts.keys()),
            "approval_denial_cached": approval_denial_cached,
        },
    )


if __name__ == "__main__":
    main()
