# -*- coding: utf-8 -*-
"""mini_langgraph.errors —— 与真实 langgraph.errors 同名同族的异常。

真实侧 `langgraph/errors.py` 还有 GraphBubbleUp / GraphValueError / InvalidUpdateError /
EmptyChannelError / EmptyInputError / GraphInterrupt / GraphRecursionError / NodeInterrupt 等；
mini 只保留核心几个，继承关系按「可被 ``except LangGraphError`` 统一捕获」设计。
"""
from __future__ import annotations


class LangGraphError(Exception):
    """所有 langgraph 异常的根（真实侧对应 LangGraphError）。"""


class GraphRecursionError(LangGraphError, RecursionError):
    """超过 recursion_limit 仍没有停止条件。文本与真实一致：

    ``Recursion limit of {n} reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.``
    """


class InvalidUpdateError(LangGraphError):
    """节点返回了非法更新（非 dict / 并发写同一个 LastValue 通道）。"""


class EmptyChannelError(LangGraphError):
    """读取尚未写入、也没有默认值的通道。"""


class EmptyInputError(LangGraphError):
    """全新的线程收到 None 输入。"""


class GraphValueError(LangGraphError, ValueError):
    """配置或输入取值为空/非法（真实侧 GraphValueError 继承 ValueError）。"""


class GraphInterrupt(LangGraphError):
    """节点内部调用 interrupt() 抛出的内部控制流异常，不应被用户代码捕获。"""

    def __init__(self, interrupt):
        super().__init__(f"Graph interrupted: {getattr(interrupt, 'value', interrupt)!r}")
        self.interrupt = interrupt
        self.interrupts = [interrupt]