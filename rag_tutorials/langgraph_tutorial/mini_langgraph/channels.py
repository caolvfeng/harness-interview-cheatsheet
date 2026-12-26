# -*- coding: utf-8 -*-
"""mini_langgraph.channels —— 状态通道（Channel）与 reducer。

真实侧 ``langgraph/channels/``：base.py（BaseChannel）、last_value.py、binop.py
（BinaryOperatorAggregate）、topic.py、ephemeral_value.py、named_barrier_value.py、
any_value.py、delta.py、untracked_value.py、transcript.py。

状态 schema 里每个字段对应一个通道：
- 普通字段（``x: int``）→ LastValue：每个超步只允许被写一次，后写覆盖；
- 带 reducer 字段（``log: Annotated[list, operator.add]``）→ BinaryOperatorAggregate：
  同一超步多个写入按顺序折叠 ``reducer(cur, new)``；
- ``messages: Annotated[list, add_messages]`` → 同样是 BinaryOperatorAggregate，reducer 是 add_messages。
"""
from __future__ import annotations

import copy
from typing import Any, Callable

from .errors import EmptyChannelError, InvalidUpdateError

MISSING = object()


class BaseChannel:
    """通道基类。``value`` 用 MISSING 表示「从未写入」，``version`` 每次写入自增。"""

    def __init__(self, typ: Any = None):
        self.typ = typ
        self.key: str = ""
        self.value: Any = MISSING
        self.version: int = 0

    # -- 读取 ---------------------------------------------------------------
    def is_set(self) -> bool:
        return self.value is not MISSING

    def get(self) -> Any:
        if self.value is MISSING:
            raise EmptyChannelError(f"Channel '{self.key}' is empty.")
        return self.value

    def empty(self) -> Any:
        raise EmptyChannelError(f"Channel '{self.key}' is empty.")

    # -- 写入 ---------------------------------------------------------------
    def update(self, values: list[Any]) -> bool:
        """把同一超步对该通道的若干次写入折叠进通道；返回是否发生变化。"""
        raise NotImplementedError

    # -- 快照 ---------------------------------------------------------------
    def checkpoint(self) -> Any:
        return MISSING if self.value is MISSING else copy.deepcopy(self.value)

    def from_checkpoint(self, value: Any) -> None:
        self.value = MISSING if value is MISSING else copy.deepcopy(value)

    def clear_ephemeral(self) -> None:
        """超步结束后的清理钩子；只有 EphemeralValue 需要。"""
        return None


class LastValue(BaseChannel):
    """每个超步最多一次写入；同一超步两个节点都写同一 key 会抛 InvalidUpdateError（真实文案一致）。"""

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        if len(values) > 1:
            raise InvalidUpdateError(
                f"At key '{self.key}': Can receive only one value per step. "
                "Use an Annotated key to handle multiple values."
            )
        self.value = values[-1]
        self.version += 1
        return True


class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True


class Topic(BaseChannel):
    """列表追加通道（真实侧 Topic 默认 accumulate=False：只保留一个超步内的写入；mini 简化为累积，见 mini_deltas）。"""

    def __init__(self, typ: Any = None, accumulate: bool = True):
        super().__init__(typ)
        self.accumulate = accumulate

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        base = list(self.value) if (self.value is not MISSING and self.accumulate) else []
        base.extend(values)
        self.value = base
        self.version += 1
        return True


class EphemeralValue(BaseChannel):
    """只在当前超步可读、超步结束后清空的通道（真实侧用于内部临时值）。"""

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        if len(values) > 1:
            raise InvalidUpdateError(
                f"At key '{self.key}': Can receive only one value per step. "
                "Use an Annotated key to handle multiple values."
            )
        self.value = values[-1]
        self.version += 1
        return True

    def clear_ephemeral(self) -> None:
        self.value = MISSING


class AnyValue(BaseChannel):
    """不做单写保护的最后写入通道（真实侧 AnyValue）。"""

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        self.value = values[-1]
        self.version += 1
        return True


__all__ = [
    "MISSING", "BaseChannel", "LastValue", "BinaryOperatorAggregate", "Topic",
    "EphemeralValue", "AnyValue",
]