#!/usr/bin/env python3
"""demo_05_acp_batch.py —— 第 5 章：ACP（JSON-RPC 线路）入口与 Batch Runner 批量任务。

对应章节：第 5 章（ACP 协议入口与批处理）。
真实源码：acp_adapter/（session.py、entry.py、tools.py、gateway_server.py）、batch_runner.py、
run_agent.py（AIAgent 作为库被调用）。mini_hermes 模块：entries.py（ACPServer、run_batch）。
"""
from __future__ import annotations

import io
import json

from _support import dumps, fresh_dir, kv, section

from mini_hermes import (AIAgent, ACPServer, HermesConfig, HermesHome, ScriptedModel, run_batch)

work = fresh_dir("demo_05_acp_batch")
config = HermesConfig(max_turns=10)


def make_agent(**kwargs):
    home = HermesHome(work / "agents").ensure()
    model = ScriptedModel("scripted", [{"content": "已记录：任务完成。"}])
    return AIAgent(model, home=home, config=config)

section("1. ACP：initialize → session/new → session/prompt 三段 JSON-RPC 调用")
server = ACPServer(make_agent)
req_init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1}}
init = server.handle(req_init)
kv("initialize agentInfo", dumps(init["result"]["agentInfo"]))

req_new = {"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"cwd": "."}}
new = server.handle(req_new)
sid = new["result"]["sessionId"]
kv("session/new 返回 sessionId", sid)

req_prompt = {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
              "params": {"sessionId": sid, "prompt": [{"type": "text", "text": "汇总本周成本"}]}}
pr = server.handle(req_prompt)
agent = server.sessions[sid]
kv("session/prompt 答复", pr["result"]["text"])
kv("usage", dumps(pr["result"]["usage"]))
kv("调用过的 methods", dumps(server.methods_called[:3]))
kv("agent 历史条数", len(agent.messages))

section("2. serve() 线路层：按行读 JSON-RPC、按行回写，三请求对应三响应")
wire = ACPServer(make_agent)
inbuf = io.StringIO("\n".join(dumps(r) for r in (req_init, req_new, req_prompt)) + "\n")
outbuf = io.StringIO()
lines = wire.serve(inbuf, outbuf)
out_lines = outbuf.getvalue().splitlines()
kv("处理请求条数", lines)
kv("响应条数", len(out_lines))
resp_ids = [json.loads(x)["id"] for x in out_lines]
kv("响应 id 序列", dumps(resp_ids))

section("3. 未知 method：返回 -32601 错误响应，携带原请求 id")
bad = server.handle({"jsonrpc": "2.0", "id": 99, "method": "frobnicate", "params": {}})
kv("错误 code", bad["error"]["code"])
kv("错误 id 保留", bad["id"] == 99)
kv("错误消息", bad["error"]["message"])

section("4. Batch Runner：同一工厂批量跑 3 条任务，每条一个全新 session")
tasks = ["任务A：汇总华东区成本", "任务B：汇总华南区成本", "任务C：汇总华北区成本"]
results = run_batch(make_agent, tasks)
kv("任务数", len(results))
for r in results:
    kv(f"{r.extra['task_index']}", r.signature())
kv("三条任务 session 互不相同", len({r.session_id for r in results}) == 3)
kv("三条答复一致", len({r.final_text for r in results}) == 1)

section("结论")
kv("一句话", "ACP 把同一内核包成 JSON-RPC 2.0 服务：initialize 协商能力、session/new 开独立会话、session/prompt 跑一轮，未知方法回标准错误码；Batch Runner 用同一工厂逐条起全新会话，互不共享历史")
