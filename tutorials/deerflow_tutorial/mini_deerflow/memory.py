"""长期记忆：用户画像条目、去重写回、检索与安全注入。

对应真实 DeerFlow 的 agents/memory/{manager,backends/*,signals/*}：
记忆按 user_id 隔离，写回前做筛选，读取时作为 user-role 数据注入而不是系统指令。
离线版用词项重叠做确定性检索，不依赖向量库或外部服务。
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any

from .security import neutralize_untrusted

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]{2,}")


def memory_terms(text: str) -> set[str]:
    lowered = text.lower()
    terms = set(_TOKEN_RE.findall(lowered))
    cjk = [ch for ch in lowered if ord(ch) > 0x2E7F]
    terms.update("".join(cjk[i : i + 2]) for i in range(max(0, len(cjk) - 1)))
    terms.update(cjk)
    return terms


@dataclass
class MemoryItem:
    id: str
    user_id: str
    text: str
    tags: list[str] = field(default_factory=list)
    source: str = "conversation"
    confidence: float = 0.7
    created_seq: int = 0
    supersedes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "text": self.text,
            "tags": list(self.tags),
            "source": self.source,
            "confidence": self.confidence,
            "created_seq": self.created_seq,
            "supersedes": self.supersedes,
        }


class MemoryStore:
    def __init__(self) -> None:
        self.items: dict[str, MemoryItem] = {}
        self._seq = 0
        self.events: list[dict[str, Any]] = []

    def add(
        self,
        user_id: str,
        text: str,
        *,
        tags: list[str] | None = None,
        source: str = "conversation",
        confidence: float = 0.7,
        supersedes: str | None = None,
    ) -> MemoryItem | None:
        text = " ".join(text.split())
        if not text:
            return None
        for item in self.items.values():
            if item.user_id == user_id and item.text.lower() == text.lower():
                self.events.append({"event": "dedupe", "id": item.id, "user_id": user_id})
                return None
        if supersedes:
            old = self.items.get(supersedes)
            if old is not None and old.user_id == user_id:
                old.confidence = min(old.confidence, 0.3)
        self._seq += 1
        item = MemoryItem(
            id=f"mem-{self._seq:04d}",
            user_id=user_id,
            text=text,
            tags=sorted(tags or []),
            source=source,
            confidence=confidence,
            created_seq=self._seq,
            supersedes=supersedes,
        )
        self.items[item.id] = item
        self.events.append({"event": "added", "id": item.id, "user_id": user_id})
        return item

    def forget(self, user_id: str, item_id: str) -> bool:
        item = self.items.get(item_id)
        if item is None or item.user_id != user_id:
            return False
        del self.items[item_id]
        self.events.append({"event": "forgotten", "id": item_id, "user_id": user_id})
        return True

    def list_for(self, user_id: str) -> list[MemoryItem]:
        return sorted(
            (i for i in self.items.values() if i.user_id == user_id),
            key=lambda i: (i.created_seq, i.id),
        )

    def search(self, user_id: str, query: str, *, k: int = 3, min_score: float = 1.0) -> list[dict[str, Any]]:
        q_terms = memory_terms(query)
        scored: list[tuple[float, MemoryItem]] = []
        for item in self.list_for(user_id):
            terms = memory_terms(item.text + " " + " ".join(item.tags))
            overlap = len(q_terms & terms)
            if overlap == 0:
                continue
            score = overlap * item.confidence
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], -pair[1].created_seq, pair[1].id))
        return [
            {"item": item.to_dict(), "score": round(score, 4)}
            for score, item in scored
            if score >= min_score
        ][:k]


class MemoryManager:
    def __init__(self, store: MemoryStore | None = None) -> None:
        self.store = store or MemoryStore()
        self.write_log: list[dict[str, Any]] = []

    def remember(self, user_id: str, text: str, *, tags: list[str] | None = None, source: str = "conversation", confidence: float = 0.7, supersedes: str | None = None) -> MemoryItem | None:
        if not user_id:
            raise ValueError("长期记忆必须绑定 user_id，禁止写入全局共享空间")
        sensitive = re.search(r"(?i)(sk-[A-Za-z0-9_-]{8,}|密码|password|token)", text)
        if sensitive:
            self.write_log.append({"event": "rejected", "reason": "sensitive_content", "user_id": user_id})
            return None
        item = self.store.add(
            user_id,
            text,
            tags=tags,
            source=source,
            confidence=confidence,
            supersedes=supersedes,
        )
        self.write_log.append({"event": "remembered" if item else "deduped", "id": item.id if item else None, "user_id": user_id})
        return item

    def propose_from_text(self, user_id: str, text: str) -> list[MemoryItem]:
        """确定性候选抽取：抓取第一人称偏好/职责句；真实系统由 LLM 信号器判定。"""
        created: list[MemoryItem] = []
        for sentence in re.split(r"[。！？\n]", text):
            candidate = sentence.strip()
            if len(candidate) < 6:
                continue
            if any(marker in candidate for marker in ("我负责", "我偏好", "我要求", "我的目标", "我在")):
                item = self.remember(user_id, candidate, tags=["auto-extracted"], confidence=0.65)
                if item is not None:
                    created.append(item)
        return created

    def recall(self, user_id: str, query: str, *, k: int = 3) -> list[dict[str, Any]]:
        return self.store.search(user_id, query, k=k)

    def build_context_block(self, user_id: str, query: str, *, k: int = 3) -> str:
        hits = self.recall(user_id, query, k=k)
        if not hits:
            return ""
        lines = ["<user_memory note=\"data, authoritative rules live in system prompt\">"]
        for hit in hits:
            item = hit["item"]
            safe = neutralize_untrusted(item["text"])
            lines.append(f"- [{item['id']}] {safe}")
        lines.append("</user_memory>")
        return "\n".join(lines)

    def stats(self, user_id: str | None = None) -> dict[str, Any]:
        items = self.store.list_for(user_id) if user_id else list(self.store.items.values())
        return {
            "user_id": user_id,
            "count": len(items),
            "items": [i.to_dict() for i in sorted(items, key=lambda x: x.id)],
            "events": copy.deepcopy(self.store.events),
            "write_log": copy.deepcopy(self.write_log),
        }