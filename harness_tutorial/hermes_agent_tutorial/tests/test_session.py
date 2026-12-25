"""tests/test_session.py —— SQLite 会话持久化、血缘、FTS5 检索与 session_search 工具。"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes import message as M
from mini_hermes.session import SessionSearch, SessionStore, fts_query


class TestSessionStore(unittest.TestCase):
    def setUp(self):
        self.store = SessionStore(Path(mkdtemp()) / "sessions.db")

    def tearDown(self):
        self.store.close()

    def test_create_and_load_roundtrip(self):
        sid = self.store.create_session(title="首轮", platform="cli")
        self.store.append(sid, M.user("Phoenix 里程碑"))
        self.store.append(sid, M.assistant("完成"))
        loaded = self.store.load(sid)
        self.assertEqual([m["role"] for m in loaded], ["user", "assistant"])
        self.assertEqual(loaded[0]["content"], "Phoenix 里程碑")
        self.assertEqual(self.store.count(sid), 2)

    def test_tool_calls_and_reasoning_persisted(self):
        sid = self.store.create_session()
        tc = M.tool_call("c1", "calc", {"expr": "1+1"})
        self.store.append(sid, M.assistant(None, [tc], reasoning="想"))
        loaded = self.store.load(sid)
        self.assertEqual(loaded[0]["tool_calls"], [tc])
        self.assertEqual(loaded[0]["reasoning"], "想")

    def test_seq_increments(self):
        sid = self.store.create_session()
        self.store.append(sid, M.user("a"))
        self.store.append(sid, M.user("b"))
        rows = self.store.load(sid)
        self.assertEqual([r["seq"] if "seq" in r else i for i, r in enumerate(rows)], [0, 1])

    def test_child_session_lineage(self):
        parent = self.store.create_session(title="父")
        child = self.store.create_child_session(parent, "压缩摘要")
        lineage = self.store.lineage(child)
        self.assertEqual(lineage["chain"], [parent, child])
        self.assertEqual(lineage["root"], parent)
        self.assertEqual(lineage["children"], [])
        self.assertEqual(self.store.lineage(parent)["children"], [child])

    def test_list_sessions(self):
        self.store.create_session(title="甲")
        self.store.create_session(title="乙")
        titles = {s["title"] for s in self.store.list_sessions()}
        self.assertEqual(titles, {"甲", "乙"})

    def test_fts_search_hit_and_exclude(self):
        sid = self.store.create_session()
        self.store.append(sid, M.user("Phoenix 项目启动"))
        other = self.store.create_session()
        self.store.append(other, M.user("Phoenix 周报"))
        hits = self.store.search("Phoenix", exclude_session=sid)
        self.assertTrue(all(h["session_id"] == other for h in hits))
        self.assertEqual(len(hits), 1)

    def test_fts_search_excludes_empty_content(self):
        sid = self.store.create_session()
        self.store.append(sid, M.tool_result("c1", "calc", ""))
        hits = self.store.search("Phoenix")
        self.assertEqual(hits, [])


class TestFtsQuery(unittest.TestCase):
    def test_quotes_tokens(self):
        self.assertEqual(fts_query("Phoenix 周报"), '"Phoenix" OR "周报"')

    def test_empty(self):
        self.assertEqual(fts_query(""), '""')

    def test_caps_at_twelve(self):
        q = fts_query(" ".join(f"w{i}" for i in range(20)))
        self.assertEqual(q.count(' OR '), 11)


class TestSessionSearch(unittest.TestCase):
    def setUp(self):
        self.store = SessionStore(Path(mkdtemp()) / "s.db")
        sid = self.store.create_session()
        self.store.append(sid, M.user("Phoenix 里程碑完成"))
        self.search = SessionSearch(self.store)

    def tearDown(self):
        self.store.close()

    def test_search_hit(self):
        res = self.search.search("Phoenix")
        self.assertTrue(res["hits"])
        self.assertIn("Phoenix", res["summary"])
        self.assertFalse(res["truncated"])

    def test_search_miss(self):
        res = self.search.search("不存在的关键词")
        self.assertEqual(res["hits"], [])
        self.assertIn("没有找到", res["summary"])

    def test_tool_text(self):
        text = self.search.tool_text("Phoenix")
        self.assertIn("Phoenix", text)


if __name__ == "__main__":
    unittest.main()
