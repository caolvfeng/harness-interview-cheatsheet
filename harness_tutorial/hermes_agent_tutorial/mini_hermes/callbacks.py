"""mini_hermes.callbacks —— 8 类回调与事件录制。

真实源码：run_agent.py 的 AIAgent.__init__ 接收 tool_progress_callback / tool_start_callback /
tool_complete_callback / thinking_callback / reasoning_callback / clarify_callback /
step_callback / stream_delta_callback / tool_gen_callback / status_callback 等回调参数。
讲义第 27 章按 8 类归并：工具进度、思考、推理、澄清、步进、流式增量、工具生成、状态。
"""
from __future__ import annotations

from typing import Any, Callable

CALLBACK_KINDS = (
    "tool_progress",   # 工具执行中（长命令的心跳/进度文本）
    "thinking",        # 模型开始思考（spinner 文案）
    "reasoning",       # 推理内容片段
    "clarify",         # 需要向用户提问
    "step",            # 每轮迭代开始
    "stream_delta",    # 流式文本增量
    "tool_generated",  # 模型生成了一次工具调用（尚未执行）
    "status",          # 会话级状态变化（压缩、回退、中断、预算）
)


class CallbackBus:
    """把回调按类别分发，并保留一份可按时间回放的事件流（供 demo 27 排障）。"""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Callable[..., Any]]] = {k: [] for k in CALLBACK_KINDS}
        self.events: list[dict[str, Any]] = []
        self.clock_ms = 0

    def on(self, kind: str, fn: Callable[..., Any]) -> "CallbackBus":
        if kind not in self._handlers:
            raise ValueError(f"未知回调类别: {kind}")
        self._handlers[kind].append(fn)
        return self

    def bind(self, **kwargs: Callable[..., Any]) -> "CallbackBus":
        for kind, fn in kwargs.items():
            self.on(kind, fn)
        return self

    def emit(self, kind: str, payload: Any, *, advance_ms: int = 0) -> None:
        self.clock_ms += advance_ms
        record = {"t_ms": self.clock_ms, "kind": kind, "payload": payload}
        self.events.append(record)
        for fn in self._handlers.get(kind, []):
            fn(payload)

    def of_kind(self, kind: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e["kind"] == kind]

    def timeline(self) -> list[str]:
        return [f"{e['t_ms']:>5}ms {e['kind']}: {e['payload']}" for e in self.events]