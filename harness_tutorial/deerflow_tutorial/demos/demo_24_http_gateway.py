"""demo_24 Gateway HTTP：线程/运行/事件/SSE 直调，鉴权、404/405/400 错误路径。

要点：
- 直接构造 GatewayApp 并调 handle(method, path, headers, body)，不起真实端口。
- 覆盖 healthz、鉴权 401、线程 CRUD、创建 run（echo 工具后回答）、state、run 详情、
  events、SSE stream，以及未知线程 404、方法不允许 405、非法 input 400。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import (
    GatewayApp,
    ScriptedChatModel,
    ToolRegistry,
    build_lead_agent,
    echo_tool,
)


def main() -> None:
    stage("装配 agent：脚本化模型先调 echo，再给最终回答")
    registry = ToolRegistry()
    registry.register(echo_tool())
    model = ScriptedChatModel(
        script=[
            {
                "content": "",
                "tool_calls": [
                    {"id": "tc-1", "name": "echo", "args": {"text": "成本 Agent 选型调研要点"}}
                ],
            }
        ],
        default_reply="调研完成：已通过 echo 工具返回要点。",
        name="scripted-24",
    )
    agent = build_lead_agent(model=model, registry=registry)
    app = GatewayApp(
        agent,
        auth_required=True,
        models=[{"name": "scripted-24", "provider": "scripted"}],
    )

    responses: list[dict[str, object]] = []

    def record(label: str, resp, summary: dict[str, object]) -> None:
        responses.append({"label": label, "status": resp.status, "summary": summary})

    stage("鉴权与线程 API")
    health = app.handle("GET", "/healthz")
    record("GET /healthz", health, {"status": health.json_body()["status"]})

    unauth = app.handle("POST", "/api/threads", body={"title": "未带身份"})
    record("POST /api/threads 无 X-User-Id", unauth, {"error_code": unauth.json_body()["error"]["code"]})

    created = app.handle(
        "POST", "/api/threads", headers={"X-User-Id": "u-1"}, body={"title": "成本调研"}
    )
    thread_id = created.json_body()["thread_id"]
    record("POST /api/threads 带 header", created, {"thread_id": thread_id})

    thread_view = app.handle("GET", f"/api/threads/{thread_id}", headers={"X-User-Id": "u-1"})
    record("GET /api/threads/{id}", thread_view, {"title": thread_view.json_body()["title"]})

    stage("创建 run（echo 工具后回答）与 run/事件/流查询")
    run_resp = app.handle(
        "POST",
        f"/api/threads/{thread_id}/runs",
        headers={"X-User-Id": "u-1"},
        body={"input": "调研成本 Agent 选型"},
    )
    run_public = run_resp.json_body()
    run_id = run_public["run_id"]
    record("POST /api/threads/{id}/runs", run_resp, {"run_status": run_public["status"]})
    run_status = run_public["status"]

    state_resp = app.handle("GET", f"/api/threads/{thread_id}/state", headers={"X-User-Id": "u-1"})
    state_body = state_resp.json_body()
    record("GET /api/threads/{id}/state", state_resp, {"title": state_body.get("title")})
    state_title = state_body.get("title")

    run_detail = app.handle("GET", f"/api/runs/{run_id}", headers={"X-User-Id": "u-1"})
    record("GET /api/runs/{id}", run_detail, {"run_status": run_detail.json_body()["status"]})

    events_resp = app.handle("GET", f"/api/runs/{run_id}/events", headers={"X-User-Id": "u-1"})
    event_count = len(events_resp.json_body()["events"])
    record("GET /api/runs/{id}/events", events_resp, {"event_count": event_count})

    stream_resp = app.handle("GET", f"/api/runs/{run_id}/stream", headers={"X-User-Id": "u-1"})
    sse_frame_count = stream_resp.body.count("id: ")
    record("GET /api/runs/{id}/stream", stream_resp, {"sse_frame_count": sse_frame_count})

    stage("错误路径：404 / 405 / 400")
    missing = app.handle("GET", "/api/threads/thread-9999", headers={"X-User-Id": "u-1"})
    record("GET 未知线程", missing, {"error_code": missing.json_body()["error"]["code"]})

    method_not_allowed = app.handle("DELETE", f"/api/threads/{thread_id}", headers={"X-User-Id": "u-1"})
    record("DELETE /api/threads/{id}", method_not_allowed, {"error_code": method_not_allowed.json_body()["error"]["code"]})

    bad_input = app.handle(
        "POST",
        f"/api/threads/{thread_id}/runs",
        headers={"X-User-Id": "u-1"},
        body={"input": ""},
    )
    record("POST run 非法 input", bad_input, {"error_code": bad_input.json_body()["error"]["code"]})

    finish(
        "demo_24_http_gateway",
        {
            "responses": responses,
            "run_status": run_status,
            "state_title": state_title,
            "sse_frame_count": sse_frame_count,
            "event_count": event_count,
        },
    )


if __name__ == "__main__":
    main()
