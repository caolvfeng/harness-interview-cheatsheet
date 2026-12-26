"""键值画像存储与 LLM 响应缓存。

真实源码锚点
------------
- 真实 LightRAG 的 KV 存储在 ``lightrag/kg/`` 各 KV 后端：实体 / 关系画像按
  名称键写入；LLM 缓存在 ``lightrag/operate.py`` 按 prompt 哈希命中，减少重复
  调用；生产后端可为 Redis / PostgreSQL / MongoDB。

mini 简化点
-----------
- KV 用字典承载；缓存键为 prompt 的 SHA-256 摘要；命中 / 未命中计数确定性可断言。
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional, Sequence

CACHE_KIND_ENTITY = "entity"
CACHE_KIND_RELATION = "relation"
CACHE_KIND_CHUNK = "chunk"


def prompt_hash(prompt: str) -> str:
    """prompt 的 SHA-256 摘要（缓存键派生，公开工具函数）。"""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


class KVStorage:
    """通用键值画像存储（实体画像 / 关系画像 / 索引键共用同一接口）。

    Args:
        kind: 画像类别标签（``entity`` / ``relation`` / ``chunk``），仅用于快照。
    """

    def __init__(self, kind: str = CACHE_KIND_ENTITY) -> None:
        self.kind: str = kind
        self._store: Dict[str, Dict[str, Any]] = {}

    def upsert(self, keys: Sequence[str], values: Sequence[Dict[str, Any]]) -> None:
        """批量写入：``keys`` 与 ``values`` 等长；同键合并字段。"""
        if len(keys) != len(values):
            raise ValueError("keys and values must have equal length")
        for key, value in zip(keys, values):
            existing = self._store.get(key)
            if existing is None:
                self._store[key] = dict(value)
            else:
                existing.update(value)

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """按键读取；未命中返回 ``None``。"""
        record = self._store.get(key)
        return dict(record) if record is not None else None

    def all(self) -> Dict[str, Dict[str, Any]]:
        """返回全部画像（键排序，副本）。"""
        return {k: dict(v) for k, v in sorted(self._store.items())}

    def keys(self) -> List[str]:
        """返回全部键（排序）。"""
        return sorted(self._store.keys())

    def delete(self, key: str) -> None:
        """删除单个键（不存在不报错）。"""
        self._store.pop(key, None)

    def count(self) -> int:
        """画像条目数。"""
        return len(self._store)

    def referenced_by(self, key: str) -> bool:
        """画像是否被任何文档引用（教学钩子；mini 由 source_id 字段判断）。"""
        record = self._store.get(key)
        return bool(record and record.get("source_id"))


class LLMCache:
    """Prompt 哈希 → 响应的确定性缓存（对应真实侧 LLM 缓存层）。"""

    def __init__(self) -> None:
        self._store: Dict[str, str] = {}
        self.hits: int = 0
        self.misses: int = 0

    @staticmethod
    def _hash(prompt: str) -> str:
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def get(self, prompt: str) -> Optional[str]:
        """读缓存；命中累加 ``hits``，未命中累加 ``misses``。"""
        key = self._hash(prompt)
        if key in self._store:
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, prompt: str, response: str) -> None:
        """写入缓存（同键覆盖）。"""
        self._store[self._hash(prompt)] = response

    def size(self) -> int:
        """缓存条目数。"""
        return len(self._store)

    def snapshot(self) -> Dict[str, int]:
        """命中 / 未命中 / 条目快照。"""
        return {"hits": self.hits, "misses": self.misses, "size": self.size()}
