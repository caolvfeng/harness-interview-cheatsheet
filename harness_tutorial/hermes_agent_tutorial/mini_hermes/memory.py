"""mini_hermes.memory —— 有界记忆 MEMORY.md / USER.md、memory 工具、MemoryManager 与外部 provider。

真实源码：tools/memory_tool.py、tools/memory_tool_store.py（MemoryStore，2200/1375 字符，
add/replace/patch/remove 与 § 分隔的条目）、agent/memory_manager.py（MemoryManager）、
agent/memory_provider.py（MemoryProvider ABC）。讲义第 12、16 章逐段讲。
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import HermesHome

ENTRY_DELIMITER = "\n§\n"
TARGET_FILES = {"memory": "MEMORY.md", "user": "USER.md"}


def _norm(text: str) -> str:
    """旧代码里的匹配会把各种引号折叠成 '，这里保持同样的宽容匹配（真实工程 _normalize_for_match）。"""
    table = {ord(c): "'" for c in "\"`\u2018\u2019\u201c\u201d"}
    return text.translate(table)


class MemoryStore:
    """两份文件、两个字符上限；超限时**拒绝写入而不是静默丢弃**（第 12、29 章）。"""

    def __init__(self, home: HermesHome | None = None, *, memory_char_limit: int = 2200, user_char_limit: int = 1375):
        self.home = home
        self.limits = {"memory": memory_char_limit, "user": user_char_limit}
        self.entries: dict[str, list[str]] = {"memory": [], "user": []}
        self.writes: list[dict[str, Any]] = []
        if home is not None:
            self.load()

    # ── 磁盘 ─────────────────────────────────────────────────────────────
    def _path(self, target: str) -> Path:
        assert self.home is not None
        return self.home.memory_path if target == "memory" else self.home.user_path

    def load(self) -> "MemoryStore":
        if self.home is None:
            return self
        for target in ("memory", "user"):
            p = self._path(target)
            if p.is_file():
                raw = p.read_text(encoding="utf-8")
                self.entries[target] = [e.strip() for e in raw.split("§") if e.strip()]
        return self

    def save(self) -> None:
        if self.home is None:
            return
        self.home.memories_dir.mkdir(parents=True, exist_ok=True)
        for target in ("memory", "user"):
            p = self._path(target)
            tmp = p.with_suffix(".md.tmp")
            tmp.write_text(self.render_target(target), encoding="utf-8")
            tmp.replace(p)

    def render_target(self, target: str) -> str:
        return ENTRY_DELIMITER.join(self.entries[target])

    def char_count(self, target: str) -> int:
        return len(self.render_target(target))

    def usage(self, target: str) -> str:
        return f"{self.char_count(target)}/{self.limits[target]}"

    # ── 四个动作 + patch ─────────────────────────────────────────────────
    def _fail(self, target: str, message: str, failure_class: str = "invalid") -> dict[str, Any]:
        return {"success": False, "target": target, "error": message, "failure_class": failure_class, "usage": self.usage(target)}

    def _ok(self, target: str, message: str) -> dict[str, Any]:
        return {"success": True, "target": target, "message": message, "usage": self.usage(target)}

    def _locate(self, target: str, old_text: str) -> tuple[int | None, str | None]:
        needle = _norm(old_text)
        hits = [i for i, e in enumerate(self.entries[target]) if needle in _norm(e)]
        if not hits:
            return None, "old_text 未匹配到任何条目"
        if len(hits) > 1:
            return None, f"old_text 匹配到 {len(hits)} 个条目，请给出更长的唯一子串"
        return hits[0], None

    def _commit(self, target: str, entries: list[str], action: str) -> dict[str, Any] | None:
        candidate = ENTRY_DELIMITER.join(entries)
        if len(candidate) > self.limits[target]:
            return self._fail(
                target,
                f"超限：写入后 {len(candidate)} 字符 > 上限 {self.limits[target]}；请先 remove/patch 或改写得更短（本次写入未生效，原内容完整保留）",
                "over_limit",
            )
        self.entries[target] = entries
        self.save()
        return None

    def add(self, target: str, content: str) -> dict[str, Any]:
        content = (content or "").strip()
        if not content:
            return self._fail(target, "content 不能为空")
        if "§" in content:
            return self._fail(target, "条目内不允许出现 § 分隔符")
        if any(_norm(content) == _norm(e) for e in self.entries[target]):
            return self._fail(target, "重复条目")
        new_entries = self.entries[target] + [content]
        err = self._commit(target, new_entries, "add")
        if err:
            return err
        self.writes.append({"action": "add", "target": target, "content": content})
        return self._ok(target, f"已添加条目（{self.usage(target)}）")

    def replace(self, target: str, old_text: str, new_content: str) -> dict[str, Any]:
        idx, why = self._locate(target, old_text)
        if idx is None:
            return self._fail(target, why or "未找到")
        new_content = (new_content or "").strip()
        if not new_content:
            return self._fail(target, "new_content 不能为空；要删除请用 remove")
        new_entries = list(self.entries[target])
        new_entries[idx] = new_content
        err = self._commit(target, new_entries, "replace")
        if err:
            return err
        self.writes.append({"action": "replace", "target": target, "old": old_text, "content": new_content})
        return self._ok(target, f"已整条替换条目 #{idx}（{self.usage(target)}）")

    def patch(self, target: str, old_text: str, new_text: str) -> dict[str, Any]:
        idx, why = self._locate(target, old_text)
        if idx is None:
            return self._fail(target, why or "未找到")
        entry = self.entries[target][idx]
        if entry.count(old_text) != 1:
            return self._fail(target, "old_text 在该条目内出现多次，请扩大上下文使其唯一")
        new_entries = list(self.entries[target])
        new_entries[idx] = entry.replace(old_text, new_text)
        err = self._commit(target, new_entries, "patch")
        if err:
            return err
        self.writes.append({"action": "patch", "target": target, "old": old_text, "content": new_text})
        return self._ok(target, f"已在条目 #{idx} 内替换子串（{self.usage(target)}）")

    def remove(self, target: str, old_text: str) -> dict[str, Any]:
        idx, why = self._locate(target, old_text)
        if idx is None:
            return self._fail(target, why or "未找到")
        removed = self.entries[target][idx]
        new_entries = [e for i, e in enumerate(self.entries[target]) if i != idx]
        err = self._commit(target, new_entries, "remove")
        if err:
            return err
        self.writes.append({"action": "remove", "target": target, "content": removed})
        return self._ok(target, f"已删除条目 #{idx}（{self.usage(target)}）")


def memory_tool(store: MemoryStore, action: str | None = None, target: str = "memory", content: str | None = None,
                old_text: str | None = None, new_text: str | None = None) -> str:
    """暴露给模型的 `memory` 工具。注意：没有 read —— 内容已在系统 prompt 的 volatile 层里。

    真实源码 tools/memory_tool.py 的 memory_tool(...) 返回 (result_text, summary)。
    """
    if target not in TARGET_FILES:
        return json.dumps({"success": False, "error": f"未知 target: {target}"}, ensure_ascii=False)
    if action == "add":
        res = store.add(target, content or "")
    elif action == "replace":
        res = store.replace(target, old_text or "", content or "")
    elif action == "patch":
        res = store.patch(target, old_text or "", new_text or "")
    elif action == "remove":
        res = store.remove(target, old_text or "")
    else:
        res = {"success": False, "error": f"未知 action: {action}（可用：add / replace / patch / remove）"}
    return json.dumps(res, ensure_ascii=False)


# ── 外部记忆提供者（第 16 章）────────────────────────────────────────────
class MemoryProvider(ABC):
    """与 agent/memory_provider.py 的 MemoryProvider 同构的最小抽象。"""

    name: str = "provider"

    def is_available(self) -> bool:
        return True

    def initialize(self, session_id: str, **kwargs: Any) -> None:  # noqa: B027 - 默认空实现
        pass

    @abstractmethod
    def system_prompt_block(self) -> str: ...

    @abstractmethod
    def prefetch(self, query: str, *, session_id: str = "") -> str: ...

    def sync_turn(self, user_content: str, assistant_content: str, *, session_id: str = "") -> None:  # noqa: B027
        pass

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        return []

    def handle_tool_call(self, tool_name: str, args: dict[str, Any], **kwargs: Any) -> str:
        raise KeyError(tool_name)

    def on_turn_start(self, turn_number: int, message: str, **kwargs: Any) -> None:  # noqa: B027
        pass

    def shutdown(self) -> None:  # noqa: B027
        pass


class KeywordMemoryProvider(MemoryProvider):
    """一个最小可用的“知识笔记”提供者：按关键词召回，用来演示内置记忆与外部提供者并行。"""

    def __init__(self, name: str = "notes", notes: dict[str, str] | None = None):
        self.name = name
        self.notes = dict(notes or {})
        self.synced: list[tuple[str, str]] = []
        self.queries: list[str] = []

    def system_prompt_block(self) -> str:
        return f"[external:{self.name}] 共 {len(self.notes)} 条知识笔记；当问题涉及这些主题时会自动召回。"

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        self.queries.append(query)
        hits = [(k, v) for k, v in self.notes.items() if any(tok and tok in query for tok in re.split(r"[\s,，。:：;；]+", k))]
        if not hits:
            return ""
        lines = [f"- {k}: {v}" for k, v in hits]
        return f"[external:{self.name} recall]\n" + "\n".join(lines)

    def sync_turn(self, user_content: str, assistant_content: str, *, session_id: str = "") -> None:
        self.synced.append((user_content, assistant_content))


class ProviderConflictError(RuntimeError):
    pass


class MemoryManager:
    """内置记忆 + 最多一个外部提供者；两者并行注入 volatile 层，互不覆盖（第 16 章）。"""

    def __init__(self, store: MemoryStore | None = None):
        self.store = store or MemoryStore()
        self.providers: list[MemoryProvider] = []
        self.last_recall: str = ""
        self.flush_log: list[str] = []

    def add_provider(self, provider: MemoryProvider) -> None:
        if not provider.is_available():
            raise ProviderConflictError(f"提供者 {provider.name} 不可用")
        if self.providers:
            raise ProviderConflictError(
                f"同时只能激活一个外部记忆提供者（已有 {self.providers[0].name}，拒绝 {provider.name}）；"
                "内置 MEMORY.md/USER.md 仍会并行工作"
            )
        self.providers.append(provider)

    def build_system_prompt(self) -> str:
        parts = []
        for target in ("memory", "user"):
            text = self.store.render_target(target)
            if text:
                parts.append(f"# {'MEMORY.md' if target == 'memory' else 'USER.md'}\n{text}")
        for p in self.providers:
            block = p.system_prompt_block()
            if block:
                parts.append(block)
        return "\n\n".join(parts)

    def prefetch_all(self, query: str, *, session_id: str = "") -> str:
        blocks = [p.prefetch(query, session_id=session_id) for p in self.providers]
        self.last_recall = "\n\n".join(b for b in blocks if b)
        return self.last_recall

    def sync_all(self, user_content: str, assistant_content: str, *, session_id: str = "") -> None:
        for p in self.providers:
            p.sync_turn(user_content, assistant_content, session_id=session_id)

    def on_pre_compress(self, messages: list[dict[str, Any]]) -> None:
        """压缩前的记忆刷盘点：记录已刷盘的记忆字符数（真实工程会触发 provider checkpoint）。"""
        self.flush_log.append(f"memory={self.store.char_count('memory')} user={self.store.char_count('user')} msgs={len(messages)}")
        self.store.save()