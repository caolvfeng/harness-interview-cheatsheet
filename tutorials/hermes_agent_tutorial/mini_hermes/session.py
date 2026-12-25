"""mini_hermes.session —— SQLite 会话持久化、FTS5 跨会话检索与压缩血缘。

真实源码：persistence/sqlite/（会话表、消息表、search.py）、tools/session_search_tool.py、
session_retention.py。标准库 sqlite3 自带 FTS5（本机 SQLite 3.53.1，ENABLE_FTS5），
因此 mini_hermes 不需要任何第三方包。讲义第 3、13 章逐段讲。
"""
from __future__ import annotations

import functools
import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from . import message as M

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    root_id TEXT,
    title TEXT DEFAULT '',
    platform TEXT DEFAULT 'cli',
    created_at REAL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT DEFAULT '',
    tool_calls TEXT,
    tool_call_id TEXT,
    name TEXT,
    reasoning TEXT,
    ts REAL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, seq);
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(content, session_id UNINDEXED, seq UNINDEXED);
"""


def _clean(content: Any) -> str:
    if content is None:
        return ""
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    # FTS5 的 content 列与原文一致即可；空串也要入库（工具消息可能 content 为空）
    return text


def fts_query(text: str) -> str:
    """把用户查询变成安全的 FTS5 MATCH 表达式：每个词加引号，词间 OR。"""
    tokens = [t.strip() for t in text.replace('"', " ").split() if t.strip()]
    if not tokens:
        return '""'
    return " OR ".join(f'"{t}"' for t in tokens[:12])


def _locked(fn):
    """把一次连接访问串行化（同一个 SessionStore 被多线程共享时使用）。"""
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return wrapper


class SessionStore:
    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self.writes = 0
        # 一条连接可能被多个线程共享（Gateway 平台线程、并发子代理），sqlite3 的连接
        # 只在“串行使用”时安全（check_same_thread=False 只关掉了线程归属检查，没有加锁）。
        # 用可重入锁把每次连接访问串行化，避免并发写时 InterfaceError / 读到中间状态。
        self._lock = threading.RLock()

    def close(self) -> None:
        self.conn.close()

    # ── 会话生命周期 ─────────────────────────────────────────────────────
    @_locked
    def create_session(self, session_id: str | None = None, *, title: str = "", platform: str = "cli",
                       parent_id: str | None = None) -> str:
        sid = session_id or f"s_{uuid.uuid4().hex[:8]}"
        root = self.root_of(parent_id) if parent_id else sid
        self.conn.execute(
            "INSERT OR IGNORE INTO sessions(id, parent_id, root_id, title, platform, created_at) VALUES (?,?,?,?,?,?)",
            (sid, parent_id, root, title, platform, time.time()),
        )
        self.conn.commit()
        return sid

    @_locked
    def root_of(self, session_id: str) -> str:
        row = self.conn.execute("SELECT root_id FROM sessions WHERE id=?", (session_id,)).fetchone()
        return row["root_id"] if row and row["root_id"] else session_id

    @_locked
    def create_child_session(self, parent_id: str, summary: str) -> str:
        """压缩产生的新会话：父子血缘靠 parent_id 串联，父会话仍完整可查（第 3、13 章）。"""
        parent = self.conn.execute("SELECT * FROM sessions WHERE id=?", (parent_id,)).fetchone()
        title = ((parent["title"] if parent else "") + " · compacted").strip()
        platform = parent["platform"] if parent else "cli"
        child = f"s_{uuid.uuid4().hex[:8]}"
        root = self.root_of(parent_id)
        self.conn.execute(
            "INSERT INTO sessions(id, parent_id, root_id, title, platform, created_at) VALUES (?,?,?,?,?,?)",
            (child, parent_id, root, title, platform, time.time()),
        )
        self.conn.commit()
        self.append(child, M.user(summary))
        return child

    @_locked
    def next_seq(self, session_id: str) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(seq), 0) AS m FROM messages WHERE session_id=?", (session_id,)).fetchone()
        return int(row["m"]) + 1

    # ── 消息读写 ─────────────────────────────────────────────────────────
    @_locked
    def append(self, session_id: str, msg: dict[str, Any]) -> int:
        seq = self.next_seq(session_id)
        content = _clean(M.content_text(msg))
        tool_calls = json.dumps(msg["tool_calls"], ensure_ascii=False) if msg.get("tool_calls") else None
        self.conn.execute(
            "INSERT INTO messages(session_id, seq, role, content, tool_calls, tool_call_id, name, reasoning, ts) VALUES (?,?,?,?,?,?,?,?,?)",
            (session_id, seq, msg["role"], content, tool_calls, msg.get("tool_call_id"), msg.get("name"),
             msg.get("reasoning"), time.time()),
        )
        # 只有“有文本的内容”进 FTS 索引（工具调用 JSON 与空内容不参与检索）
        if content.strip() and msg["role"] in ("user", "assistant", "tool"):
            self.conn.execute("INSERT INTO messages_fts(content, session_id, seq) VALUES (?,?,?)", (content, session_id, seq))
        self.conn.commit()
        self.writes += 1
        return seq

    def append_many(self, session_id: str, messages: list[dict[str, Any]]) -> None:
        for m in messages:
            self.append(session_id, m)

    @_locked
    def load(self, session_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM messages WHERE session_id=? ORDER BY seq ASC", (session_id,)).fetchall()
        return [self._row_to_msg(r) for r in rows]

    @staticmethod
    def _row_to_msg(r: sqlite3.Row) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": r["role"], "content": r["content"] or ""}
        if r["tool_calls"]:
            msg["tool_calls"] = json.loads(r["tool_calls"])
        if r["tool_call_id"]:
            msg["tool_call_id"] = r["tool_call_id"]
        if r["name"]:
            msg["name"] = r["name"]
        if r["reasoning"]:
            msg["reasoning"] = r["reasoning"]
        return msg

    @_locked
    def count(self, session_id: str) -> int:
        row = self.conn.execute("SELECT COUNT(*) AS c FROM messages WHERE session_id=?", (session_id,)).fetchone()
        return int(row["c"])

    @_locked
    def list_sessions(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM sessions ORDER BY created_at ASC").fetchall()
        return [dict(r) for r in rows]

    # ── 血缘 ─────────────────────────────────────────────────────────────
    @_locked
    def lineage(self, session_id: str) -> dict[str, Any]:
        chain: list[str] = []
        cur = session_id
        while cur:
            chain.append(cur)
            row = self.conn.execute("SELECT parent_id FROM sessions WHERE id=?", (cur,)).fetchone()
            cur = row["parent_id"] if row and row["parent_id"] else None
        chain.reverse()
        children = [r["id"] for r in self.conn.execute("SELECT id FROM sessions WHERE parent_id=?", (session_id,)).fetchall()]
        return {"chain": chain, "root": chain[0], "children": children, "depth": len(chain) - 1}

    # ── FTS5 检索 ────────────────────────────────────────────────────────
    @_locked
    def search(self, query: str, *, limit: int = 5, exclude_session: str | None = None) -> list[dict[str, Any]]:
        expr = fts_query(query)
        sql = (
            "SELECT session_id, seq, snippet(messages_fts, 0, '[', ']', '…', 14) AS snippet, bm25(messages_fts) AS score "
            "FROM messages_fts WHERE messages_fts MATCH ? ORDER BY score LIMIT ?"
        )
        rows = self.conn.execute(sql, (expr, limit * 3)).fetchall()
        out: list[dict[str, Any]] = []
        seen: set[tuple[str, int]] = set()
        for r in rows:
            key = (r["session_id"], r["seq"])
            if key in seen or r["session_id"] == exclude_session:
                continue
            seen.add(key)
            title_row = self.conn.execute("SELECT title FROM sessions WHERE id=?", (r["session_id"],)).fetchone()
            out.append({
                "session_id": r["session_id"], "seq": r["seq"], "snippet": r["snippet"],
                "score": round(float(r["score"]), 3), "title": title_row["title"] if title_row else "",
                "citation": f"[{r['session_id']}:{r['seq']}]",
            })
            if len(out) >= limit:
                break
        return out


class SessionSearch:
    """`session_search` 工具：FTS5 召回 → 截断片段 → 带出处的摘要（第 13 章）。"""

    def __init__(self, store: SessionStore, summarizer: Callable[[str, list[dict[str, Any]]], str] | None = None,
                 max_chars: int = 1200):
        self.store = store
        self.summarizer = summarizer or self._default_summary
        self.max_chars = max_chars
        self.calls: list[dict[str, Any]] = []

    @staticmethod
    def _default_summary(query: str, hits: list[dict[str, Any]]) -> str:
        if not hits:
            return f"没有找到与「{query}」相关的历史会话。"
        lines = [f"关于「{query}」共命中 {len(hits)} 条历史记录："]
        for h in hits:
            lines.append(f"- {h['citation']} {h['snippet']}")
        return "\n".join(lines)

    def search(self, query: str, *, limit: int = 5, exclude_session: str | None = None) -> dict[str, Any]:
        hits = self.store.search(query, limit=limit, exclude_session=exclude_session)
        summary = self.summarizer(query, hits)
        truncated = len(summary) > self.max_chars
        if truncated:
            summary = summary[: self.max_chars].rstrip() + "…"
        result = {"query": query, "hits": hits, "summary": summary, "truncated": truncated}
        self.calls.append(result)
        return result

    def tool_text(self, query: str, **kwargs: Any) -> str:
        return json.dumps(self.search(query, **kwargs), ensure_ascii=False)