"""demo_21 调度任务：Scheduler 只决定「何时」，复用同一 Run 生命周期跑非交互 run。

要点：
- 极简调度计划（cron 列表 + due 判定）产出一次 run 请求；调度器不决定模型怎么执行。
- 内部调用方 internal_caller=True 可携带 context={"non_interactive": True} 创建 run；
  非交互 run 中 ask_clarification 工具被拒（clarification_disabled），run 仍走到 completed。
- 普通客户端 internal_caller=False 伪造 non_interactive / 身份字段时，sanitize 一律丢弃重盖。
"""
from __future__ import annotations

import json

from _common import stage, finish

from mini_deerflow import (
    GatewayApp,
    ScriptedChatModel,
    Tool,
    ToolRegistry,
    build_lead_agent,
    sanitize_run_context,
)
from mini_deerflow.messages import AIMessage, ToolMessage


def _ask_clarification_tool() -> Tool:
    return Tool(
        name="ask_clarification",
        description="向用户提问以澄清需求（仅交互 run 可用）",
        parameters={
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
            "additionalProperties": False,
        },
        handler=lambda args, ctx: f"【澄清】{args['question']}",
        source="builtin",
    )


def main() -> None:
    # ---- 1. 调度计划：只产出「何时跑」的判定，不碰执行策略 -----------------
    stage("调度计划：cron 列表 + due 判定（Scheduler 不决定如何执行）")
    plan = {
        "crons": ["0 9 * * 1-5"],
        "planned_tick": 100,
        "current_tick": 100,
    }
    schedule_due = plan["current_tick"] >= plan["planned_tick"]
    print(f"crons={plan['crons']} due={schedule_due}")

    # ---- 2. 装配 agent：脚本化模型先请求澄清，被拒后给出最终回答 -------------
    registry = ToolRegistry()
    registry.register(_ask_clarification_tool())
    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "tc-1",
                        "name": "ask_clarification",
                        "args": {"question": "成本 Agent 的使用范围是部门级还是企业级？"},
                    }
                ],
            }
        ],
        default_reply="在未获澄清的前提下，按部门级成本 Agent 场景给出结论。",
        name="scripted-21",
    )
    agent = build_lead_agent(model=model, registry=registry)
    app = GatewayApp(agent, auth_required=True, models=[{"name": "scripted-21", "provider": "scripted"}])

    # ---- 3. 内部调用方创建非交互 run -------------------------------------
    stage("内部调用方 internal_caller=True，携带 non_interactive=True")
    t_resp = app.handle(
        "POST",
        "/api/threads",
        headers={"X-User-Id": "scheduler-1"},
        body={"title": "调度任务-非交互"},
    )
    thread_id = t_resp.json_body()["thread_id"]
    run_resp = app.handle(
        "POST",
        f"/api/threads/{thread_id}/runs",
        headers={"X-User-Id": "scheduler-1"},
        body={"input": "研究成本 Agent 落地路径", "context": {"non_interactive": True}},
        internal_caller=True,
    )
    run_public = run_resp.json_body()
    run_id = run_public["run_id"]
    print(f"internal run status={run_public['status']} run_id={run_id}")

    result = app.run_results[run_id]
    clarification_error_code = None
    for msg in result.messages:
        if isinstance(msg, ToolMessage) and msg.is_error:
            clarification_error_code = json.loads(msg.content)["code"]
    run_status = run_public["status"]
    event_types = [e.type for e in app.runs.events(run_id)]
    print(f"clarification_error_code={clarification_error_code}")
    print(f"event_types={event_types}")

    # 普通客户端用自己身份创建线程，伪造 non_interactive / 身份字段，验证 sanitize 丢弃
    stage("普通客户端 internal_caller=False，伪造 non_interactive 与身份字段")
    t_attacker = app.handle(
        "POST",
        "/api/threads",
        headers={"X-User-Id": "attacker"},
        body={"title": "普通客户端"},
    )
    tid_attacker = t_attacker.json_body()["thread_id"]
    spoofed = app.handle(
        "POST",
        f"/api/threads/{tid_attacker}/runs",
        headers={"X-User-Id": "attacker"},
        body={
            "input": "普通客户端请求",
            "context": {"non_interactive": True, "user_id": "attacker", "roles": ["admin"]},
            "config": {"configurable": {"github_token": "ghp_faketoken123456", "sandbox_id": "evil-box"}},
        },
        internal_caller=False,
    )
    client_public = spoofed.json_body()
    client_record = app.runs.get_run(client_public["run_id"])
    client_run_status = client_public["status"]
    client_context = client_record.config.get("context", {})
    print(f"client run status={client_run_status}")
    print(f"client context keys={sorted(client_context.keys())}")

    # 直接调用 sanitize，保留 dropped / restamped / 结果供快照核对
    sanitized = sanitize_run_context(
        {"non_interactive": True, "user_id": "attacker", "roles": ["admin"], "sandbox_id": "evil-box"},
        {"configurable": {"github_token": "ghp_faketoken123456", "non_interactive": True}},
        authenticated_user_id="attacker",
        internal_caller=False,
    )

    finish(
        "demo_21_scheduler_noninteractive",
        {
            "schedule_due": schedule_due,
            "plan": {"crons": plan["crons"], "planned_tick": plan["planned_tick"]},
            "run_status": run_status,
            "clarification_error_code": clarification_error_code,
            "event_types": event_types,
            "sanitized_dropped": sanitized.dropped,
            "sanitized_restamped": sanitized.restamped,
            "sanitized_context": {
                k: v for k, v in sanitized.context.items()
                if k in {"non_interactive", "user_id", "auth_source", "sandbox_id"}
            },
            "client_run_status": client_run_status,
            "client_context_keys": sorted(client_context.keys()),
            "client_non_interactive_present": "non_interactive" in client_context,
        },
    )


if __name__ == "__main__":
    main()
