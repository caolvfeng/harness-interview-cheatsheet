#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_26_workflow_engine.py —— 第 26 章 Workflow 引擎：Event / Step / Context 扇出汇聚

对应章节：第 26 章（RAG 组成 11–12 · 工作流引擎）
真实源码：llama_index/core/workflow/（仅再导出，实体在独立包 llama-index-workflows）；
          workflows/workflow.py（Workflow）、workflows/context.py（Context / send_event / collect_events）
mini 模块：mini_llamaindex/workflow.py（Workflow / StartEvent / StopEvent / Event / Context / step）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_26_workflow_engine.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import run_async, section, kv  # noqa: E402

from llama_index.core.workflow import (  # noqa: E402
    Workflow, StartEvent, StopEvent, Event, Context, step,
)

import mini_llamaindex as m  # noqa: E402


# ───────────────────────────── 真实侧工作流 ─────────────────────────────


class TaskA(Event):
    value: str


class TaskB(Event):
    value: str


class FanOut(Workflow):
    @step
    async def start(self, ctx: Context, ev: StartEvent) -> list[TaskA | TaskB]:
        ctx.send_event(TaskA(value="a"))
        ctx.send_event(TaskB(value="b"))
        return []

    @step
    async def collect(self, ctx: Context, ev: TaskA | TaskB) -> StopEvent | None:
        done = ctx.collect_events(ev, [TaskA, TaskB])
        if done is None:
            return None
        return StopEvent(result=[e.value for e in done])


class Drain(Workflow):
    """拓扑上声明返回 StopEvent，但运行期永不产出（用于观察超时/无终止错误）。"""

    @step
    async def start(self, ctx: Context, ev: StartEvent) -> StopEvent:
        return None


# ───────────────────────────── mini 侧工作流 ─────────────────────────────


class MiniTaskA(m.Event):
    value: str


class MiniTaskB(m.Event):
    value: str


class MiniFanOut(m.Workflow):
    @m.step
    async def start(self, ctx: m.Context, ev: m.StartEvent) -> list[m.Event]:
        ctx.send_event(MiniTaskA(value="a"))
        ctx.send_event(MiniTaskB(value="b"))
        return []

    @m.step
    async def collect(self, ctx: m.Context, ev: m.Event) -> m.StopEvent:
        done = ctx.collect_events(ev, [MiniTaskA, MiniTaskB])
        if done is None:
            return None
        return m.StopEvent(result=[e.value for e in done])


class MiniDrain(m.Workflow):
    @m.step
    async def start(self, ctx: m.Context, ev: m.StartEvent) -> m.StopEvent:
        return None


def main() -> None:
    section("1. 真实侧：StartEvent 扇出两个 TaskEvent，collect_events 收齐后 StopEvent")
    kv("Workflow.__module__", Workflow.__module__)

    async def run_real() -> list:
        wf = FanOut(timeout=2)
        return await wf.run(query="线束")

    r_result = run_async(run_real())
    kv("汇聚结果", r_result)

    section("2. 真实侧：永不发 StopEvent 的拓扑（超时观察）")
    try:
        async def run_drain_real() -> None:
            wf = Drain(timeout=2)
            await wf.run(query="x")
        run_async(run_drain_real())
        kv("无 StopEvent 结果", "未抛异常")
    except Exception as exc:
        kv("异常类型", f"{type(exc).__module__}.{type(exc).__name__}")
        kv("异常文案（前 40 字）", str(exc)[:40])

    section("3. mini 侧：同名事件流")
    kv("Workflow.__module__", m.Workflow.__module__)
    m_result = MiniFanOut().run(query="线束")
    kv("汇聚结果", m_result.result)

    section("4. mini 侧：队列耗尽但无 StopEvent")
    try:
        MiniDrain().run(query="x")
        kv("无 StopEvent 结果", "未抛异常")
    except m.WorkflowRuntimeError as exc:
        kv("异常类型", f"{type(exc).__module__}.{type(exc).__name__}")
        kv("异常文案", str(exc)[:40])

    section("5. 对照小结")
    kv("一致性 汇聚结果一致", r_result == m_result.result == ["a", "b"])
    kv("一致性 扇出/汇聚机制一致", hasattr(m.Context, "send_event") and hasattr(Context, "send_event"))
    kv("已知差异", "真实 Workflow 实体在独立包 workflows（core 仅一行再导出），构造期静态校验事件拓扑"
                 "（produced/consumed 配对、必须出现 StopEvent），运行期不发 StopEvent 超时抛 WorkflowTimeoutError；"
                 "mini 是单线程顺序主循环，无静态拓扑校验，队列耗尽抛 WorkflowRuntimeError(no stop event)；"
                 "真实 collect_events 按 Counter 计数重复类型，mini 每种期望类型只取一条，同类多事件需拆成不同类型")


if __name__ == "__main__":
    main()
