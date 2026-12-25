"""demo_25 HITL 审批：send_email 需要人工批准，批准执行 / 拒绝驳回两条路径。

要点：
- 线程1：run 后状态 interrupted，interrupts 带 pending 审批请求；resume 批准 → completed，工具真正执行。
- 线程2：同样 run；resume 拒绝 → completed，ToolMessage is_error 且 content 含 approval_denied，模型第二回合回复已取消发送。
- 展示审批 store 计数与事件类型。
"""
from __future__ import annotations

import json

from _common import stage, finish

from mini_deerflow import (
    AIMessage,
    GatewayApp,
    ScriptedChatModel,
    Tool,
    ToolMessage,
    ToolRegistry,
    build_lead_agent,
)


def _send_email_tool() -> Tool:
    return Tool(
        name="send_email",
        description="把报告发送给指定收件人（需要人工批准）",
        parameters={
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to"],
            "additionalProperties": False,
        },
        handler=lambda args, ctx: f"邮件已发送给 {args['to']}",
        requires_approval=True,
        source="configured",
    )


def _tool_message(messages, name: str) -> dict[str, object]:
    for msg in messages:
        if isinstance(msg, ToolMessage) and msg.name == name:
            return {"is_error": msg.is_error, "content": msg.content, "name": msg.name}
    return {"is_error": None, "content": "", "name": name}


def main() -> None:
    registry = ToolRegistry()
    registry.register(_send_email_tool())
    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "tc-mail-1",
                        "name": "send_email",
                        "args": {"to": "cost-owner@example.com", "subject": "成本 Agent 报告", "body": "见附件"},
                    }
                ],
            },
            AIMessage(content="邮件已送达，已回复用户：报告已发出。"),
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "tc-mail-2",
                        "name": "send_email",
                        "args": {"to": "cost-owner@example.com", "subject": "成本 Agent 报告", "body": "见附件"},
                    }
                ],
            },
            AIMessage(content="已取消发送邮件。"),
        ],
        name="scripted-25",
    )
    agent = build_lead_agent(model=model, registry=registry)
    app = GatewayApp(agent, auth_required=True)

    # ---- 线程1：批准 ------------------------------------------------------
    stage("线程1：run → interrupted → resume 批准")
    t1 = app.handle("POST", "/api/threads", headers={"X-User-Id": "u-1"}, body={"title": "审批-批准"})
    tid1 = t1.json_body()["thread_id"]
    r1 = app.handle(
        "POST",
        f"/api/threads/{tid1}/runs",
        headers={"X-User-Id": "u-1"},
        body={"input": "把成本 Agent 报告发给负责人"},
    )
    pub1 = r1.json_body()
    rid1 = pub1["run_id"]
    pending_request = pub1["interrupts"][0]["requests"][0]
    approved_run_status = pub1["status"]
    print(f"approved run status={approved_run_status} request={pending_request['request_id']}")

    resume_ok = app.handle(
        "POST",
        f"/api/threads/{tid1}/resume",
        headers={"X-User-Id": "u-1"},
        body={"decisions": [{"request_id": pending_request["request_id"], "decision": "approved", "decided_by": "u-1"}]},
    )
    pub1r = resume_ok.json_body()
    approved_resume_status = pub1r["status"]
    approved_output = pub1r["output"]
    approved_tool_message = _tool_message(app.run_results[rid1].messages, "send_email")
    print(f"approved resume status={approved_resume_status} output={approved_output}")

    # ---- 线程2：拒绝 ------------------------------------------------------
    stage("线程2：run → interrupted → resume 拒绝")
    t2 = app.handle("POST", "/api/threads", headers={"X-User-Id": "u-1"}, body={"title": "审批-拒绝"})
    tid2 = t2.json_body()["thread_id"]
    r2 = app.handle(
        "POST",
        f"/api/threads/{tid2}/runs",
        headers={"X-User-Id": "u-1"},
        body={"input": "把成本 Agent 报告发给负责人"},
    )
    pub2 = r2.json_body()
    rid2 = pub2["run_id"]
    pending2 = pub2["interrupts"][0]["requests"][0]
    denied_run_status = pub2["status"]

    resume_deny = app.handle(
        "POST",
        f"/api/threads/{tid2}/resume",
        headers={"X-User-Id": "u-1"},
        body={"decisions": [{"request_id": pending2["request_id"], "decision": "denied", "decided_by": "u-1"}]},
    )
    pub2r = resume_deny.json_body()
    denied_resume_status = pub2r["status"]
    denied_output = pub2r["output"]
    denied_tool_message = _tool_message(app.run_results[rid2].messages, "send_email")
    denied_has_code = "approval_denied" in denied_tool_message["content"]
    print(f"denied resume status={denied_resume_status} output={denied_output} code_present={denied_has_code}")

    approval_counts = app.agent.approvals.store.stats()["counts"]
    event_types = sorted({e.type for e in app.runs.events(rid1)} | {e.type for e in app.runs.events(rid2)})

    finish(
        "demo_25_approval_hitl",
        {
            "approved": {
                "run_status": approved_run_status,
                "resume_status": approved_resume_status,
                "output": approved_output,
                "approval_counts": approval_counts,
                "tool_message": approved_tool_message,
            },
            "denied": {
                "run_status": denied_run_status,
                "resume_status": denied_resume_status,
                "output": denied_output,
                "tool_message": {**denied_tool_message, "approval_denied_present": denied_has_code},
            },
            "pending_request": pending_request,
            "event_types": event_types,
        },
    )


if __name__ == "__main__":
    main()
