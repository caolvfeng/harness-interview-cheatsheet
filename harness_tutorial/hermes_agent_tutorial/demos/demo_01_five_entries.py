#!/usr/bin/env python3
"""demo_01_five_entries.py —— 一个 AIAgent，五种入口：库 / CLI / Gateway / ACP / Batch。

对应章节：第 1 章（五种入口共用 AIAgent）、第 5 章（ACP 与批处理）。
真实源码：cli.py、gateway/run.py、acp_adapter/、batch_runner.py、run_agent.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import (AIAgent, HermesConfig, HermesHome, ScriptedModel, run_acp, run_batch, run_cli,
                         run_gateway, run_library)

work = fresh_dir("demo_01_five_entries")
config = HermesConfig(max_turns=10)


def make_agent(home_name: str, replies: list[str] | None = None):
    def _make(cwd=None, **kwargs):
        home = HermesHome(work / home_name).ensure()
        script = [{"content": r} for r in (replies or ["收到：已记录本周成本数据。"])]
        return AIAgent(ScriptedModel("scripted", script), home=home, config=config)
    return _make


section("① Python 库：直接 new AIAgent → chat()")
lib = run_library(make_agent("lib"), "记录本周 BOM 成本")
kv("signature", lib.signature())
kv("events", [e["type"] for e in lib.events])

section("② CLI：逐行读入，同一 agent 多轮，/exit 退出")
cli = run_cli(make_agent("cli", ["收到：已记录本周成本数据。", "线束清单已收到。"]), ["记录本周 BOM 成本", "再看看线束", "/exit"])
kv("signature", cli.signature())
kv("outputs", cli.outputs)

section("③ Gateway：一条 MessageEvent 走授权 → 会话键 → AIAgent → 回传")
gw = run_gateway(make_agent("gw"), platform="telegram", chat_id="chat_100", user_id="u_42",
                 text="记录本周 BOM 成本", home=HermesHome(work / "gw").ensure())
kv("signature", gw.signature())
kv("status / session_key", dumps(gw.extra))

section("④ ACP：JSON-RPC 2.0 的 initialize → session/new → session/prompt")
acp = run_acp(make_agent("acp"), "记录本周 BOM 成本")
kv("signature", acp.signature())
kv("methods", acp.extra["methods"])
kv("stdio 线路回显行数", acp.extra["stdio_lines"])

section("⑤ Batch Runner：同一工厂批量跑 3 条任务，每条一个全新会话")
batch = run_batch(make_agent("batch"), ["任务A：汇总华东区", "任务B：汇总华南区", "任务C：汇总华北区"])
kv("tasks", len(batch))
for r in batch:
    kv(f"task{r.extra['task_index']}", r.signature())

section("对照：五种入口共用同一个内核")
kv("入口数", 5)
kv("库/CLI/Gateway/ACP 的最终答复一致", len({lib.final_text, cli.outputs[0], gw.final_text, acp.final_text}) == 1)
kv("每个入口都产出相同的事件骨架（step → request → api_call → final）", all(
    [e["type"] for e in r.events if e["type"] in ("step", "request", "api_call", "final")]
    == ["step", "request", "api_call", "final"] for r in (lib, gw, acp)))
kv("库入口历史条数（1 user + 1 assistant）", lib.history_len)