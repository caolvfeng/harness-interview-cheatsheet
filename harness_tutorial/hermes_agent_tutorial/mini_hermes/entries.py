"""mini_hermes.entries —— 同一个 AIAgent 的五种入口：CLI / Gateway / ACP / Batch / Python 库。

真实源码：cli.py、gateway/run.py、acp_adapter/（session.py、entry.py、tools.py、gateway_server.py）、
batch_runner.py、run_agent.py（AIAgent.chat / run_conversation 作为库被直接调用）。
讲义第 1、5 章逐段讲。
"""
from __future__ import annotations

import io
import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from .config import HermesConfig
from .gateway import FakePlatform, GatewayRunner, MessageEvent


@dataclass
class EntryResult:
    entry: str
    final_text: str
    session_id: str
    history_len: int
    events: list[dict[str, Any]] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    iterations: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def signature(self) -> str:
        return f"{self.entry}: session={self.session_id} msgs={self.history_len} iters={self.iterations} out={self.final_text[:40]!r}"


# ① Python 库：直接 new AIAgent 然后 chat()
def run_library(make_agent: Callable[[], Any], text: str) -> EntryResult:
    agent = make_agent()
    res = agent.run_conversation(text)
    return EntryResult("library", res.final_text, res.session_id, len(agent.messages), res.events, [res.final_text], res.iterations)


# ② CLI：交互式逐行读，/exit 退出；同一个 agent 多轮
def run_cli(make_agent: Callable[[], Any], lines: list[str]) -> EntryResult:
    agent = make_agent()
    outputs: list[str] = []
    all_events: list[dict[str, Any]] = []
    iters = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line in ("/exit", "/quit"):
            outputs.append("(exit)")
            break
        res = agent.run_conversation(line)
        outputs.append(res.final_text)
        all_events.extend(res.events)
        iters += res.iterations
    final = outputs[-1] if outputs else ""
    return EntryResult("cli", final, agent.session_id, len(agent.messages), all_events, outputs, iters)


# ③ Gateway：一条 MessageEvent 走完整路由
def run_gateway(make_agent: Callable[[], Any], *, platform: str = "telegram", chat_id: str = "c1",
                user_id: str = "u1", text: str = "", home: Any = None, chat_type: str = "dm") -> EntryResult:
    adapter = FakePlatform(platform)
    runner = GatewayRunner(home=home, platforms={platform: adapter}, make_agent=lambda **kw: make_agent(),
                           config=HermesConfig(), allowlist={f"{platform}:{user_id}"})
    reply = runner.handle(MessageEvent(platform=platform, chat_id=chat_id, user_id=user_id, text=text, chat_type=chat_type))
    agent = next(iter(runner.agents.values()), None)
    return EntryResult(
        "gateway", reply.reply, reply.session_id, len(agent.messages) if agent else 0,
        list(agent.events) if agent else [], [m["text"] for m in adapter.outbox],
        agent.iteration_budget.used if agent else 0, {"status": reply.status, "session_key": reply.session_key},
    )


# ④ Batch Runner：同一工厂批量跑多条任务，每条一个全新会话
def run_batch(make_agent: Callable[[], Any], tasks: list[str]) -> list[EntryResult]:
    out: list[EntryResult] = []
    for i, task in enumerate(tasks):
        agent = make_agent()
        res = agent.run_conversation(task)
        out.append(EntryResult("batch", res.final_text, res.session_id, len(agent.messages), res.events,
                               [res.final_text], res.iterations, {"task_index": i}))
    return out


# ⑤ ACP：stdio 上的 JSON-RPC 2.0（initialize → session/new → session/prompt）
class ACPServer:
    """acp_adapter 的最小等价物：把 agent 暴露给 IDE 的 JSON-RPC 服务端。"""

    def __init__(self, make_agent: Callable[..., Any]):
        self.make_agent = make_agent
        self.sessions: dict[str, Any] = {}
        self.methods_called: list[str] = []

    def _ok(self, req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _err(self, req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        method = req.get("method", "")
        self.methods_called.append(method)
        req_id = req.get("id")
        params = req.get("params") or {}
        if method == "initialize":
            return self._ok(req_id, {
                "protocolVersion": 1, "agentInfo": {"name": "mini_hermes", "version": "0.1"},
                "agentCapabilities": {"promptCapabilities": {"image": False}},
            })
        if method == "session/new":
            agent = self.make_agent(cwd=params.get("cwd"))
            sid = f"acp_{uuid.uuid4().hex[:8]}"
            self.sessions[sid] = agent
            return self._ok(req_id, {"sessionId": sid})
        if method == "session/prompt":
            agent = self.sessions.get(params.get("sessionId", ""))
            if agent is None:
                return self._err(req_id, -32602, "unknown sessionId")
            blocks = params.get("prompt") or []
            text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
            res = agent.run_conversation(text)
            return self._ok(req_id, {"stopReason": "end_turn", "text": res.final_text,
                                     "usage": {"iterations": res.iterations, "messages": len(agent.messages)}})
        if method == "session/cancel":
            return self._ok(req_id, {"cancelled": True})
        return self._err(req_id, -32601, f"method not found: {method}")

    def serve(self, instream: io.TextIOBase, outstream: io.TextIOBase) -> int:
        """按行读 JSON-RPC 请求、写 JSON-RPC 响应；返回处理条数。"""
        count = 0
        for line in instream:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError:
                outstream.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
                continue
            outstream.write(json.dumps(self.handle(req), ensure_ascii=False) + "\n")
            outstream.flush()
            count += 1
        return count


def run_acp(make_agent: Callable[..., Any], text: str) -> EntryResult:
    """进程内跑一轮 ACP：initialize → session/new → session/prompt（再经 stdio 线路回放一遍）。"""
    server = ACPServer(make_agent)
    req_init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1}}
    init = server.handle(req_init)
    req_new = {"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": "."}}
    new = server.handle(req_new)
    sid = new["result"]["sessionId"]
    req_prompt = {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
                  "params": {"sessionId": sid, "prompt": [{"type": "text", "text": text}]}}
    pr = server.handle(req_prompt)
    agent = server.sessions[sid]
    res = pr["result"]
    # 把同样的三条请求经 stdio 线路层再走一遍（用独立 server，避免重复消费同一会话）
    wire = ACPServer(make_agent)
    inbuf = io.StringIO("\n".join(json.dumps(r, ensure_ascii=False) for r in (req_init, req_new, req_prompt)) + "\n")
    outbuf = io.StringIO()
    wire.serve(inbuf, outbuf)
    return EntryResult("acp", res["text"], sid, len(agent.messages), list(agent.events), [res["text"]],
                       res["usage"]["iterations"], {"methods": server.methods_called[:3], "stdio_lines": len(outbuf.getvalue().splitlines()),
                                                     "agentInfo": init["result"]["agentInfo"]["name"]})