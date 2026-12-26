"""缓存层：内存字典、JSON 文件落盘与 ``cacher`` 装饰器。

真实源码锚点
------------
- 真实侧 ``src/ragas/cache.py``：``DiskCacheBackend(cache_dir=".cache")``
  （P3-5，目录是当前目录相对路径，非 appdirs/XDG）；``cacher`` 装饰器按
  func + args + kwargs 生成缓存键（L184-L235）；``cacher(None)`` 原样返回函数。

mini 简化点
-----------
- 内存后端为 dict；文件后端为单 JSON（无 TTL、无过期淘汰）；键由函数限定名
  与参数规范化表示的 SHA-256 截断生成；不引入 diskcache 第三方依赖。
"""

from __future__ import annotations

import json
import os
from functools import wraps
from typing import Any, Callable, Dict, Optional

from .errors import CacheKeyError
from .utils import stable_hash


def _generate_cache_key(func: Callable[..., Any], args: tuple, kwargs: dict) -> str:
    """按 func + args + kwargs 生成确定性缓存键（对应真实侧 ``_generate_cache_key``）。"""
    qualname = getattr(func, "__qualname__", getattr(func, "__name__", str(func)))
    normalized = json.dumps(
        {"args": list(args), "kwargs": dict(sorted(kwargs.items()))},
        ensure_ascii=False,
        sort_keys=True,
    )
    return stable_hash(f"{qualname}|{normalized}", length=24)


class InMemoryCache:
    """内存缓存后端：键值字典。"""

    def __init__(self) -> None:
        self._store: Dict[str, Any] = {}

    def get(self, key: str) -> Any:
        """取缓存值；未命中抛 ``CacheKeyError``。"""
        if key not in self._store:
            raise CacheKeyError(f"cache miss: {key}")
        return self._store[key]

    def set(self, key: str, value: Any) -> None:
        """写入缓存值。"""
        self._store[key] = value

    def has(self, key: str) -> bool:
        """是否命中缓存。"""
        return key in self._store

    def clear(self) -> None:
        """清空缓存。"""
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


class FileCache:
    """JSON 文件缓存后端：读写单文件，构造时懒加载。

    Args:
        path: JSON 文件路径；缺省不落盘（仅内存字典）。
    """

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path
        self._store: Dict[str, Any] = {}
        if path and os.path.exists(path):
            with open(path, "r", encoding="utf-8") as handle:
                self._store = json.load(handle)

    def _persist(self) -> None:
        if not self.path:
            return
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(self._store, handle, ensure_ascii=False, indent=2)

    def get(self, key: str) -> Any:
        if key not in self._store:
            raise CacheKeyError(f"cache miss: {key}")
        return self._store[key]

    def set(self, key: str, value: Any) -> None:
        self._store[key] = value
        self._persist()

    def has(self, key: str) -> bool:
        return key in self._store

    def clear(self) -> None:
        self._store.clear()
        self._persist()

    def __len__(self) -> int:
        return len(self._store)


def cacher(cache: Optional[Any] = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """缓存装饰器工厂：命中缓存直接返回，未命中执行并回写。

    Args:
        cache: 缓存后端（``InMemoryCache`` / ``FileCache``）；``None`` 时原样
            返回被装饰函数（真实侧 ``cacher(None)`` 口径，不加缓存）。

    Returns:
        装饰器；被装饰函数保持原签名。
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if cache is None:
            return func

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _generate_cache_key(func, args, kwargs)
            if cache.has(key):
                return cache.get(key)
            value = func(*args, **kwargs)
            cache.set(key, value)
            return value

        return wrapper

    return decorator
