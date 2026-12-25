#!/usr/bin/env python3
"""demo_11_compress_cache.py —— 第 11 章：上下文压缩（50% 预检 / 成对不拆 / 父子血缘）与缓存断点。

对应章节：第 11 章（上下文压缩与缓存）。
真实源码：agent/context_compressor.py（4931 行）、agent/turn_context_compaction.py、
agent/context_engine/contract.py:182（ContextEngine ABC）、hermes_cli/config_defaults.py:569（threshold 0.50）、
agent/prompt_caching.py:18（PromptCachePlan）。
mini_hermes 模块：compaction.py、prompt.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import message as M
from mini_hermes.compaction import ContextCompressor
from mini_hermes.prompt import CachePlan, PromptBuilder
from mini_hermes.session import SessionStore

work = fresh_dir("demo_11_compress_cache")
store = SessionStore(work / "sessions.db")


def make_history(turns: int) -> list[dict]:
    msgs = [M.system("You are Hermes.")]
    for i in range(turns):
        msgs.append(M.user(f"成本问题第 {i} 条：线束选型与 BOM 成本对比清单明细"))
        msgs.append(M.assistant(f"答复第 {i} 条：已汇总对应明细与出处"))
    # 末尾挂一个不能被压缩边界切开的工具对
    msgs.append(M.assistant(None, [M.tool_call("c1", "calc", {"expr": "1+1"} )]))
    msgs.append(M.tool_result("c1", "calc", "2"))
    return msgs


section("1. 压力判断：50% 预检阈值，未达阈值只跳过不压缩")
light = make_history(2)
comp = ContextCompressor(context_window=160, preflight_ratio=0.50, hygiene_ratio=0.85, keep_last=2)
kv("light 压力", round(comp.pressure(light), 3))
kv("预检是否触发", comp.should_compress_preflight(light))
skipped = comp.compress(light, reason="preflight")
kv("skipped.happened", skipped.happened)
kv("skipped.reason", skipped.reason)
kv("skipped.strategy", skipped.strategy)

section("2. 达到预检阈值：折叠早段，保留尾部，工具对整体划入保留侧")
heavy = make_history(10)
kv("heavy 压力", round(comp.pressure(heavy), 3))
kv("预检触发", comp.should_compress_preflight(heavy))
sid = store.create_session(title="demo11-parent")
store.append_many(sid, heavy)
result = comp.compress(heavy, reason="preflight", session_id=sid, session_store=store)
kv("happened", result.happened)
kv("reason", result.reason)
kv("strategy", result.strategy)
kv("dropped / kept", f"{result.dropped} / {result.kept}")
kv("boundary", result.boundary)
kv("memory_flushed", result.memory_flushed)
kv("摘要首行", result.summary.splitlines()[0])
kv("压缩后消息条数", len(result.messages))
kv("压缩后首条角色", result.messages[0]["role"])
kv("压缩后无连续 user（R5）", all(
    not (result.messages[i]["role"] == "user" and result.messages[i - 1]["role"] == "user")
    for i in range(1, len(result.messages))))

section("3. 父子会话血缘：压缩产生子会话，父会话完整可查")
lineage = store.lineage(result.child_session_id)
kv("chain", lineage["chain"])
kv("root", lineage["root"])
kv("depth", lineage["depth"])
kv("父会话消息数", store.count(sid))
kv("子会话消息数", store.count(result.child_session_id))

section("4. 摘要回退：主摘要器抛错时落到 fallback，策略标记 fallback")
def _bad_summarizer(msgs):
    raise ValueError("empty")

flaky = ContextCompressor(context_window=160, keep_last=2,
                          summarizer=_bad_summarizer,
                          fallback_summarizer=lambda msgs: "回退摘要：保留用户目标与关键数字")
fb = flaky.compress(heavy, reason="preflight")
kv("fallback.happened", fb.happened)
kv("fallback.strategy", fb.strategy)
kv("fallback 摘要含回退文案", "回退摘要" in fb.summary)

section("5. 缓存断点：stable / context 尾各打缓存标记，volatile 尾不打")
tiers = PromptBuilder.build(
    identity="You are Hermes, a general-purpose agent.",
    soul="回答先给结论。",
    tool_guidance="Use tools when they help.",
    skills_index="- weekly-report: 每周成本报告",
    context_files=[("BOM.md", "线束成本口径：含税单价")],
    memory_snapshot="用户偏好：先结论后依据",
    user_profile="成本工程师，常用 Python",
    date_line="2026-01-01 (demo clock)",
)
plan = CachePlan(ttl="5m")
blocks = plan.mark_system(tiers)
for i, block in enumerate(blocks):
    kv(f"system block[{i}] 带 cache_control", "cache_control" in block)
kv("stable 块打标", "cache_control" in blocks[0])
kv("context 块打标", "cache_control" in blocks[1])
kv("volatile 块不打标", "cache_control" not in blocks[2])
marked = plan.mark_messages(heavy)
last = marked[-1]
kv("最后一条消息带移动断点", "cache_control" in last)
kv("断点标记", dumps(plan.marker_block()))

section("6. 压缩后重建：stable 层逐字节不变，保住上游前缀缓存")
stable_before = tiers.render_tier("stable")
tiers.volatile.append("# MEMORY.md\n新一轮任务细节")
stable_after = tiers.render_tier("stable")
kv("stable 字节一致", stable_before == stable_after)
kv("volatile 已刷新", "新一轮任务细节" in tiers.render_tier("volatile"))

section("结论")
kv("一句话", "压缩在 50% 预检点折叠早段且不拆工具对，父子会话靠血缘串联；缓存断点只打在稳定前缀上，volatile 层每次会话才变一次")
