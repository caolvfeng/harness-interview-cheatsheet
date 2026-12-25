"""迷你 Gateway HTTP handler：无框架、可直调、也可用标准库起服务。

对应真实 DeerFlow 的 app/gateway/app.py + routers/{threads,thread_runs,runs}.py：
- 线程 CRUD 与 state 查询
- 创建 run（同步执行）与 run/event/SSE 查询
- HITL resume
- 鉴权与 run-context 信任边界
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .agent import AgentRunResult, LeadAgent
from .messages import messages_to_dicts
from .runtime import RunManager, RunStatus, StreamBridge
from .security import sanitize_run_context

JSON_HEADERS = {"Content-Type": "application/json; charset=utf-8"}
SSE_HEADERS = {"Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-cache"}


@dataclass
class HTTPRequest:
    method: str
    path: str
    headers: dict[str, str] = field(default_factory=dict)
    body: Any = None
    query: dict[str, list[str]] = field(default_factory=dict)
    internal_caller: bool = False


@dataclass
class HTTPResponse:
    status: int
    headers: dict[str, str] = field(default_factory=lambda: dict(JSON_HEADERS))
    body: str = ""

    def json_body(self) -> Any:
        return json.loads(self.body) if self.body else None

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "headers": dict(self.headers), "body": self.body}


def _error(status: int, code: str, message: str, **extra: Any) -> HTTPResponse:
    payload = {"error": {"code": code, "message": message, **extra}}
    return HTTPResponse(status=status, body=json.dumps(payload, ensure_ascii=False, sort_keys=True))


class GatewayApp:
    def __init__(
        self,
        agent: LeadAgent,
        *,
        run_manager: RunManager | None = None,
        auth_required: bool = True,
        default_user_id: str = "user-1",
        models: list[dict[str, Any]] | None = None,
    ) -> None:
        self.agent = agent
        self.runs = run_manager or RunManager()
        self.bridge = StreamBridge(self.runs)
        self.auth_required = auth_required
        self.default_user_id = default_user_id
        self.models = models or []
        self.threads: dict[str, dict[str, Any]] = {}
        self._thread_seq = 0
        self.run_results: dict[str, AgentRunResult] = {}

    # ---- helpers -------------------------------------------------------
    def create_thread(self, *, title: str | None = None, user_id: str | None = None) -> dict[str, Any]:
        self._thread_seq += 1
        thread_id = f"thread-{self._thread_seq:04d}"
        thread = {
            "thread_id": thread_id,
            "title": title or "新对话",
            "user_id": user_id or self.default_user_id,
            "run_ids": [],
        }
        self.threads[thread_id] = thread
        return dict(thread)

    def _auth(self, request: HTTPRequest) -> tuple[str | None, HTTPResponse | None]:
        if not self.auth_required:
            return request.headers.get("X-User-Id", self.default_user_id), None
        headers = {k.lower(): v for k, v in request.headers.items()}
        user_id = headers.get("x-user-id")
        if not user_id:
            return None, _error(401, "unauthorized", "缺少 X-User-Id 请求头")
        return user_id, None

    @staticmethod
    def _body_dict(request: HTTPRequest) -> tuple[dict[str, Any] | None, HTTPResponse | None]:
        body = request.body
        if body is None or body == "":
            return {}, None
        if isinstance(body, (bytes, bytearray)):
            body = body.decode("utf-8")
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                return None, _error(400, "invalid_json", "请求体不是合法 JSON")
        if not isinstance(body, dict):
            return None, _error(400, "invalid_body", "请求体必须是 JSON object")
        return body, None

    def _thread_state(self, thread_id: str) -> dict[str, Any]:
        cp = self.agent.checkpointer.get(thread_id)
        if cp is None:
            return {"thread_id": thread_id, "exists": False, "messages": [], "checkpoint_id": None}
        state = cp.state
        ui_messages = [
            {
                "role": m.role,
                "content": m.content,
                "tool_calls": [c.to_dict() for c in getattr(m, "tool_calls", [])],
                "tool_call_id": getattr(m, "tool_call_id", None),
                "is_error": getattr(m, "is_error", False),
                "metadata": {k: v for k, v in m.metadata.items() if k in {"kind", "truncated", "source"}},
            }
            for m in state.get("messages", [])
        ]
        return {
            "thread_id": thread_id,
            "exists": True,
            "checkpoint_id": cp.checkpoint_id,
            "next": cp.next,
            "checkpoint_status": cp.status,
            "title": state.get("title"),
            "messages": ui_messages,
            "todos": state.get("todos") or [],
            "artifacts": state.get("artifacts") or [],
            "active_skills": state.get("active_skills") or [],
            "usage": state.get("usage") or {},
            "interrupted": bool(state.get("__interrupt__")),
        }

    def _run_public(self, run_id: str) -> dict[str, Any]:
        run = self.runs.get_run(run_id)
        if run is None:
            raise KeyError(run_id)
        public = run.to_dict()
        result = self.run_results.get(run_id)
        public["checkpoint_id"] = result.checkpoint_id if result else None
        public["usage"] = dict(result.usage) if result else {}
        public["interrupts"] = result.interrupts if result else []
        return public

    # ---- request dispatch ---------------------------------------------
    def handle(self, method: str, raw_path: str, *, headers: dict[str, str] | None = None, body: Any = None, internal_caller: bool = False) -> HTTPResponse:
        parsed = urlsplit(raw_path)
        path = parsed.path.rstrip("/") or "/"
        query = parse_qs(parsed.query, keep_blank_values=True)
        request = HTTPRequest(
            method=method.upper(),
            path=path,
            headers={k: str(v) for k, v in (headers or {}).items()},
            body=body,
            query=query,
            internal_caller=internal_caller,
        )
        try:
            return self._dispatch(request)
        except KeyError as exc:
            return _error(404, "not_found", str(exc))
        except Exception as exc:  # handler 不泄栈到客户端
            return _error(500, "internal_error", f"{type(exc).__name__}: {exc}")

    def _dispatch(self, req: HTTPRequest) -> HTTPResponse:
        path, method = req.path, req.method
        if path == "/healthz":
            if method != "GET":
                return _error(405, "method_not_allowed", "仅支持 GET")
            return HTTPResponse(200, body=json.dumps({"status": "ok", "service": "mini-deerflow-gateway", "version": "2.3.0-dev"}, sort_keys=True))

        user_id, auth_error = self._auth(req)
        if auth_error is not None:
            return auth_error

        if path == "/api/models" and method == "GET":
            return HTTPResponse(200, body=json.dumps({"models": self.models}, ensure_ascii=False, sort_keys=True))

        if path == "/api/threads":
            if method == "POST":
                body, err = self._body_dict(req)
                if err:
                    return err
                thread = self.create_thread(title=body.get("title"), user_id=user_id)
                return HTTPResponse(201, body=json.dumps(thread, ensure_ascii=False, sort_keys=True))
            if method == "GET":
                items = [dict(t) for t in self.threads.values() if t["user_id"] == user_id]
                return HTTPResponse(200, body=json.dumps({"threads": sorted(items, key=lambda t: t["thread_id"])}, ensure_ascii=False, sort_keys=True))
            return _error(405, "method_not_allowed", "仅支持 GET/POST")

        m = re.fullmatch(r"/api/threads/([^/]+)", path)
        if m:
            thread_id = m.group(1)
            thread = self.threads.get(thread_id)
            if thread is None or thread["user_id"] != user_id:
                return _error(404, "thread_not_found", f"线程不存在：{thread_id}")
            if method != "GET":
                return _error(405, "method_not_allowed", "仅支持 GET")
            payload = dict(thread)
            payload["state"] = self._thread_state(thread_id)
            return HTTPResponse(200, body=json.dumps(payload, ensure_ascii=False, sort_keys=True))

        m = re.fullmatch(r"/api/threads/([^/]+)/state", path)
        if m:
            thread_id = m.group(1)
            thread = self.threads.get(thread_id)
            if thread is None or thread["user_id"] != user_id:
                return _error(404, "thread_not_found", f"线程不存在：{thread_id}")
            if method != "GET":
                return _error(405, "method_not_allowed", "仅支持 GET")
            return HTTPResponse(200, body=json.dumps(self._thread_state(thread_id), ensure_ascii=False, sort_keys=True))

        m = re.fullmatch(r"/api/threads/([^/]+)/runs", path)
        if m:
            thread_id = m.group(1)
            thread = self.threads.get(thread_id)
            if thread is None or thread["user_id"] != user_id:
                return _error(404, "thread_not_found", f"线程不存在：{thread_id}")
            if method == "GET":
                rid = [r for r in thread["run_ids"]]
                return HTTPResponse(200, body=json.dumps({"runs": [self._run_public(x) for x in rid]}, ensure_ascii=False, sort_keys=True))
            if method != "POST":
                return _error(405, "method_not_allowed", "仅支持 GET/POST")
            return self._create_and_execute_run(req, thread_id, user_id)

        m = re.fullmatch(r"/api/threads/([^/]+)/resume", path)
        if m:
            thread_id = m.group(1)
            thread = self.threads.get(thread_id)
            if thread is None or thread["user_id"] != user_id:
                return _error(404, "thread_not_found", f"线程不存在：{thread_id}")
            if method != "POST":
                return _error(405, "method_not_allowed", "仅支持 POST")
            return self._resume(thread_id, user_id, req)

        m = re.fullmatch(r"/api/runs/([^/]+)", path)
        if m:
            run_id = m.group(1)
            run = self.runs.get_run(run_id)
            if run is None:
                return _error(404, "run_not_found", f"run 不存在：{run_id}")
            if method != "GET":
                return _error(405, "method_not_allowed", "仅支持 GET")
            return HTTPResponse(200, body=json.dumps(self._run_public(run_id), ensure_ascii=False, sort_keys=True))

        m = re.fullmatch(r"/api/runs/([^/]+)/events", path)
        if m:
            run_id = m.group(1)
            run = self.runs.get_run(run_id)
            if run is None:
                return _error(404, "run_not_found", f"run 不存在：{run_id}")
            after = int((req.query.get("after_seq") or ["0"])[0] or 0)
            events = [e.to_dict() for e in self.runs.events(run_id, after_seq=after)]
            return HTTPResponse(200, body=json.dumps({"events": events}, ensure_ascii=False, sort_keys=True))

        m = re.fullmatch(r"/api/runs/([^/]+)/stream", path)
        if m:
            run_id = m.group(1)
            run = self.runs.get_run(run_id)
            if run is None:
                return _error(404, "run_not_found", f"run 不存在：{run_id}")
            headers = {k.lower(): v for k, v in req.headers.items()}
            after = int((req.query.get("after_seq") or ["0"])[0] or 0)
            text = self.bridge.stream_text(run_id, after_seq=after, last_event_id=headers.get("last-event-id"))
            return HTTPResponse(200, headers=dict(SSE_HEADERS), body=text)

        return _error(404, "route_not_found", f"未知路由：{method} {path}")

    def _create_and_execute_run(self, req: HTTPRequest, thread_id: str, user_id: str) -> HTTPResponse:
        body, err = self._body_dict(req)
        if err:
            return err
        input_text = body.get("input", body.get("message"))
        if not isinstance(input_text, str) or not input_text.strip():
            return _error(400, "invalid_input", "input 必须是非空字符串")
        sanitized = sanitize_run_context(
            body.get("context") if isinstance(body.get("context"), dict) else {},
            body.get("config") if isinstance(body.get("config"), dict) else {},
            authenticated_user_id=user_id,
            internal_caller=req.internal_caller,
        )
        interactive = not bool(sanitized.context.get("non_interactive", False))
        run = self.runs.create_run(
            thread_id,
            input_text,
            config={**sanitized.config, "context": sanitized.context, "dropped": sanitized.dropped},
            metadata={"user_id": user_id, "internal_caller": req.internal_caller},
        )
        self.threads[thread_id]["run_ids"].append(run.run_id)

        def runner(ctx):
            result = self.agent.run(
                thread_id,
                input_text,
                run_id=ctx.run_id,
                user_id=user_id,
                interactive=interactive,
                event_sink=lambda etype, data, ns="root": ctx.emit(etype, data, namespace=ns),
            )
            self.run_results[ctx.run_id] = result
            if result.status == "interrupted":
                self.runs.runs[ctx.run_id].metadata["interrupt_reason"] = "approval_required"
                self.runs.runs[ctx.run_id].metadata["interrupts"] = result.interrupts
                return {"status": RunStatus.INTERRUPTED, "output": "", "error": None, "checkpoint_id": result.checkpoint_id}
            if result.status == "failed":
                return {"status": RunStatus.FAILED, "output": "", "error": result.error or {"code": "agent_failed"}, "checkpoint_id": result.checkpoint_id}
            return {"status": RunStatus.COMPLETED, "output": result.output, "checkpoint_id": result.checkpoint_id}

        self.runs.execute(run.run_id, runner)
        return HTTPResponse(200, body=json.dumps(self._run_public(run.run_id), ensure_ascii=False, sort_keys=True))

    def _resume(self, thread_id: str, user_id: str, req: HTTPRequest) -> HTTPResponse:
        body, err = self._body_dict(req)
        if err:
            return err
        decisions = body.get("decisions")
        if not isinstance(decisions, list):
            return _error(400, "invalid_decisions", "decisions 必须是数组")
        cp = self.agent.checkpointer.get(thread_id)
        if cp is None or not cp.state.get("__interrupt__"):
            return _error(409, "no_pending_interrupt", "线程当前没有待处理中断")
        run_ids = self.threads[thread_id]["run_ids"]
        if not run_ids:
            return _error(409, "no_run", "线程没有可恢复的 run")
        run = self.runs.get_run(run_ids[-1])
        if run is None:
            return _error(409, "no_run", "线程没有可恢复的 run")
        if run.status != RunStatus.INTERRUPTED:
            return _error(409, "run_not_interrupted", f"最近 run 状态为 {run.status}")

        result = self.agent.resume(
            thread_id,
            decisions,
            user_id=user_id,
            event_sink=lambda etype, data, ns="root": self.runs.emit(run.run_id, etype, data, namespace=ns),
        )
        self.run_results[run.run_id] = result
        run.output = result.output
        run.error = result.error
        if result.status == "completed":
            run.status = RunStatus.COMPLETED
            self.runs.emit(run.run_id, "run.finished", {"output": result.output[:200], "resumed": True})
        elif result.status == "interrupted":
            run.status = RunStatus.INTERRUPTED
            run.metadata["interrupts"] = result.interrupts
            self.runs.emit(run.run_id, "run.interrupted", {"resumed": True})
        else:
            run.status = RunStatus.FAILED
            self.runs.emit(run.run_id, "run.failed", result.error or {"code": "resume_failed"})
        return HTTPResponse(200, body=json.dumps(self._run_public(run.run_id), ensure_ascii=False, sort_keys=True))


def _make_handler(app: GatewayApp):
    class Handler(BaseHTTPRequestHandler):
        def _serve(self, method: str) -> None:
            length = int(self.headers.get("Content-Length", "0") or 0)
            raw_body = self.rfile.read(length) if length else b""
            headers = {k: v for k, v in self.headers.items()}
            resp = app.handle(method, self.path, headers=headers, body=raw_body or None)
            data = resp.body.encode("utf-8")
            self.send_response(resp.status)
            for key, value in resp.headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            self._serve("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._serve("POST")

        def log_message(self, fmt: str, *args: Any) -> None:  # 保持演示输出干净
            return

    return Handler


def serve_gateway(app: GatewayApp, host: str = "127.0.0.1", port: int = 8001) -> None:
    """仅绑定回环地址；与真实 DeerFlow 的 loopback-by-default 入口约定一致。"""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("教学网关只允许绑定回环地址")
    server = ThreadingHTTPServer((host, port), _make_handler(app))
    print(f"mini-deerflow gateway listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()