"""workflow.py —— RAG 组成 11–12（工作流引擎 Workflow）。

对应真实源码（实体在独立包 ``llama-index-workflows``，顶层模块名 ``workflows``）：
- workflows/workflow.py   —— Workflow 主循环、step 注册与事件分派
- workflows/context.py    —— Context（store / send_event / collect_events）
- workflows/event.py      —— Event / StartEvent / StopEvent
- workflows/step.py       —— ``@step`` 装饰器
- workflows/errors.py     —— WorkflowRuntimeError
- llama_index/core/workflow/ 下为 core 层再导出（仅一行重定向）

mini 版简化：
- 真实 Workflow 支持并发任务、超时控制、人工中断、事件流订阅与子工作流；
  mini 版是单线程顺序主循环：取事件 → 命中 step → 同步调用或 await 协程 → 结果入队；
- 真实 collect_events 按期望事件类型阻塞等待并支持多实例计数；mini 版在 Context 内
  按类型缓存，收齐每种期望事件后按 expected 顺序返回；
- 真实 step 支持 ``@step`` 注解的事件类型、事件通配与 hook；mini 版只读取参数 ``ev``
  的类型注解，注解缺失或不是 Event 子类时抛 TypeError。
"""
from __future__ import annotations

import asyncio
import inspect
import typing
from typing import Any, Optional


# ───────────────────────────── 事件 ─────────────────────────────


class Event:
    """工作流事件基类：每个关键字参数变成实例属性。"""

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)


class StartEvent(Event):
    """工作流启动事件（真实：``workflows/event.py`` 的 StartEvent）。"""


class StopEvent(Event):
    """工作流终止事件：``result`` 为最终结果。"""

    def __init__(self, result: Any = None, **kwargs: Any) -> None:
        self.result = result
        super().__init__(**kwargs)


class WorkflowRuntimeError(Exception):
    """工作流运行期错误（对齐 ``workflows/errors.py``）。"""


# ───────────────────────────── 上下文 ─────────────────────────────


class Context:
    """工作流上下文：共享 store、事件队列扇出与事件汇聚缓冲。

    真实对应：``workflows/context.py`` 的 Context。
    """

    def __init__(self, workflow: "Workflow") -> None:
        self.workflow = workflow
        self.store: dict[str, Any] = {}
        self.streamed_events: list[Event] = []
        self._queue: Optional[list[Event]] = None
        self._buffer: dict[type, list[Event]] = {}

    # ── 共享状态 ──────────────────────────────────────────────────

    def get(self, key: str, default: Any = None) -> Any:
        return self.store.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.store[key] = value

    # ── 事件扇出 / 汇聚 ───────────────────────────────────────────

    def send_event(self, event: Event) -> None:
        """把事件放入工作流队列（扇出：可向多个下游 step 发送）。"""
        if self._queue is not None:
            self._queue.append(event)

    def collect_events(self, event: Event, expected: list[type]) -> Optional[list[Event]]:
        """收集事件；每种期望类型都收齐后按 ``expected`` 顺序返回，否则返回 None。"""
        expected_types = list(expected)
        self._buffer.setdefault(type(event), []).append(event)
        for expected_type in expected_types:
            if not self._buffer.get(expected_type):
                return None
        return [self._buffer[expected_type].pop(0) for expected_type in expected_types]

    def write_event_to_stream(self, ev: Event) -> None:
        """记录到调试事件流（真实侧对应事件流订阅钩子）。"""
        self.streamed_events.append(ev)


# ───────────────────────────── 装饰器 ─────────────────────────────


def step(fn: Any) -> Any:
    """``@step`` 装饰器：给函数打上标记并原样返回（真实：``workflows/step.py``）。"""
    fn.__workflow_step__ = True  # type: ignore[attr-defined]
    return fn


# ───────────────────────────── 工作流 ─────────────────────────────


def _event_type_of(fn: Any) -> type:
    """从 step 函数签名中读取名为 ``ev`` 的参数类型注解。

    模块开启 ``from __future__ import annotations`` 后注解是惰性字符串，
    这里用 ``get_type_hints`` 解析回真实类型。
    """
    sig = inspect.signature(fn)
    if "ev" not in sig.parameters:
        raise TypeError(f"step {fn!r} 缺少名为 ev 的事件参数")
    hints = typing.get_type_hints(fn)
    annotation = hints.get("ev", inspect.Parameter.empty)
    if annotation is inspect.Parameter.empty:
        raise TypeError(f"step {fn!r} 的 ev 参数缺少类型注解")
    if not (isinstance(annotation, type) and issubclass(annotation, Event)):
        raise TypeError(f"step {fn!r} 的 ev 类型注解必须是 Event 子类，得到 {annotation!r}")
    return annotation


class Workflow:
    """工作流主循环（对齐 ``workflows/workflow.py`` 的 Workflow）。

    Args:
        timeout: 超时（mini 版保留参数，暂不生效）。
        max_steps: 最多触发的 step 次数，超出抛 WorkflowRuntimeError。
    """

    def __init__(self, timeout: Optional[float] = None, max_steps: int = 100) -> None:
        self.timeout = timeout
        self.max_steps = max_steps
        self._steps: list[tuple[Any, type]] = []
        self.trace: list[tuple[str, str]] = []
        self._discover_class_steps()

    # ── step 注册 ──────────────────────────────────────────────────

    def _discover_class_steps(self) -> None:
        """扫描类 MRO 上所有带 ``@step`` 标记的方法（含父类）。"""
        for klass in type(self).__mro__:
            for attr_name, attr_value in vars(klass).items():
                if callable(attr_value) and getattr(attr_value, "__workflow_step__", False):
                    self.add_step(getattr(self, attr_name))

    def add_step(self, fn: Any) -> None:
        """注册一个模块级函数或绑定方法作为 step。"""
        self._steps.append((fn, _event_type_of(fn)))

    # ── 主循环 ──────────────────────────────────────────────────

    async def run_async(self, **kwargs: Any) -> StopEvent:
        """异步主循环：支持协程 step。"""
        ctx = Context(self)
        queue: list[Event] = [StartEvent(**kwargs)]
        ctx._queue = queue
        step_count = 0

        while queue:
            event = queue.pop(0)
            if isinstance(event, StopEvent):
                return event

            for fn, accepted_type in list(self._steps):
                if not issubclass(type(event), accepted_type):
                    continue
                step_count += 1
                if step_count > self.max_steps:
                    raise WorkflowRuntimeError("max_steps exceeded")
                self.trace.append((getattr(fn, "__name__", str(fn)), type(event).__name__))

                result = fn(ctx, event)
                if inspect.iscoroutine(result):
                    result = await result
                self._enqueue(result, queue)

        raise WorkflowRuntimeError("no stop event")

    def run(self, **kwargs: Any) -> StopEvent:
        """同步入口：内部用 ``asyncio.run`` 驱动异步主循环。"""
        return asyncio.run(self.run_async(**kwargs))

    # ── 内部 ─────────────────────────────────────────────────────

    @staticmethod
    def _enqueue(result: Any, queue: list[Event]) -> None:
        if result is None:
            return
        if isinstance(result, Event):
            queue.append(result)
        elif isinstance(result, (list, tuple)):
            for item in result:
                if isinstance(item, Event):
                    queue.append(item)
