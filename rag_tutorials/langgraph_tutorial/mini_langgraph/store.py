# -*- coding: utf-8 -*-
"""mini_langgraph.store —— 跨线程长期记忆 Store（复刻 langgraph.store.memory.InMemoryStore）。

真实侧 ``InMemoryStore`` 支持层级命名空间 ``(ns1, ns2, ...)``、可选向量索引（index 配置）；
mini 只实现键值 + 简单子串/词重叠检索：``put / get / search / delete / list_namespaces``。
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def _normalize_ns(namespace: Sequence[str] | str) -> tuple[str, ...]:
    if isinstance(namespace, str):
        return tuple(p for p in namespace.split(".") if p)
    return tuple(namespace)


@dataclass
class SearchItem:
    """search() 的返回项（真实侧 ``Item``：value、key、namespace、created_at、updated_at、score）。"""

    value: dict
    key: str
    namespace: tuple
    created_at: str | None = None
    updated_at: str | None = None
    score: float | None = None

    def __getitem__(self, item):
        return getattr(self, item)


class InMemoryStore:
    """内存键值存储；命名空间是 tuple，key 是字符串，value 是 dict。"""

    def __init__(self, *, index: Any = None):
        # index 在真实侧是 IndexConfig（embed/fields/dims），mini 接受但忽略，只用词重叠打分
        self.index = index
        self._data: dict[tuple[str, ...], dict[str, dict]] = {}

    # -- 写 ------------------------------------------------------------------
    def put(self, namespace: Sequence[str] | str, key: str, value: dict) -> None:
        ns = _normalize_ns(namespace)
        if not ns:
            raise ValueError("Namespace cannot be empty.")
        if not isinstance(value, dict):
            raise TypeError("Store value must be a dict.")
        now = _now_iso()
        bucket = self._data.setdefault(ns, {})
        created = bucket[key]["created_at"] if key in bucket else now
        bucket[key] = {"value": copy.deepcopy(value), "created_at": created, "updated_at": now}

    def delete(self, namespace: Sequence[str] | str, key: str) -> None:
        ns = _normalize_ns(namespace)
        if ns in self._data:
            self._data[ns].pop(key, None)

    # -- 读 ------------------------------------------------------------------
    def get(self, namespace: Sequence[str] | str, key: str) -> SearchItem | None:
        ns = _normalize_ns(namespace)
        rec = self._data.get(ns, {}).get(key)
        if rec is None:
            return None
        return SearchItem(value=copy.deepcopy(rec["value"]), key=key, namespace=ns,
                          created_at=rec["created_at"], updated_at=rec["updated_at"])

    def search(
        self,
        namespace_prefix: Sequence[str] | str,
        *,
        query: str | None = None,
        filter: dict | None = None,
        limit: int = 10,
        refresh_ttl: bool | None = None,
    ) -> list[SearchItem]:
        prefix = _normalize_ns(namespace_prefix)
        items: list[SearchItem] = []
        for ns in sorted(self._data):
            if ns[: len(prefix)] != prefix:
                continue
            for key in sorted(self._data[ns]):
                rec = self._data[ns][key]
                if filter and not _matches(rec["value"], filter):
                    continue
                score = None if query is None else _score(query, rec["value"])
                if query is not None and score == 0.0:
                    continue
                items.append(SearchItem(value=copy.deepcopy(rec["value"]), key=key, namespace=ns,
                                        created_at=rec["created_at"], updated_at=rec["updated_at"],
                                        score=score))
        if query is not None:
            items.sort(key=lambda it: (-(it.score or 0.0), it.namespace, it.key))
        return items[:limit]

    def list_namespaces(
        self,
        prefix: Sequence[str] | str | None = None,
        *,
        suffix: Sequence[str] | str | None = None,
        max_depth: int | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[tuple]:
        p = _normalize_ns(prefix) if prefix is not None else ()
        s = _normalize_ns(suffix) if suffix is not None else None
        out = []
        for ns in sorted(self._data):
            if ns[: len(p)] != p:
                continue
            if s is not None and ns[len(ns) - len(s):] != s:
                continue
            out.append(ns)
        return out[offset: offset + limit]


def _matches(value: dict, flt: dict) -> bool:
    for k, v in flt.items():
        cur: Any = value
        for part in str(k).split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return False
        if isinstance(v, dict) and len(v) == 1:
            op, operand = next(iter(v.items()))
            if op == "$eq" and cur != operand:
                return False
            if op == "$ne" and cur == operand:
                return False
            if op == "$gt" and not (cur > operand):
                return False
            if op == "$gte" and not (cur >= operand):
                return False
            if op == "$lt" and not (cur < operand):
                return False
            if op == "$lte" and not (cur <= operand):
                return False
        elif cur != v:
            return False
    return True


def _tokens(text: str) -> list[str]:
    return [t for t in text.lower().replace("_", " ").split() if t]


def _score(query: str, value: dict) -> float:
    hay = json.dumps(value, ensure_ascii=False, default=str).lower()
    q = query.strip().lower()
    if not q:
        return 0.0
    score = 0.0
    if q in hay:
        score += 1.0
    for tok in _tokens(q):
        if tok in hay:
            score += 1.0
    return score


__all__ = ["InMemoryStore", "SearchItem"]