"""tests/test_compaction.py —— 压力阈值、切点保对、摘要策略、血缘与刷盘回调。"""
from __future__ import annotations

import unittest

from mini_hermes import message as M
from mini_hermes.compaction import ContextCompressor, default_summarizer
from mini_hermes.session import SessionStore
from tests._helpers import mk_home, cleanup_home


def _msgs(n: int) -> list[dict]:
    out = [M.system("s")]
    for i in range(n):
        out.append(M.user(f"问题编号 {i} " + "x" * 30))
        out.append(M.assistant(f"答复 {i} " + "y" * 30))
    return out


class TestPressure(unittest.TestCase):
    def setUp(self):
        self.c = ContextCompressor(context_window=1000, preflight_ratio=0.5, hygiene_ratio=0.85)

    def test_pressure_ratio(self):
        msgs = _msgs(20)
        self.assertGreater(self.c.pressure(msgs), 0)

    def test_preflight_hygiene_thresholds(self):
        weak = ContextCompressor(context_window=100_000)
        self.assertFalse(weak.should_compress_preflight(_msgs(2)))
        self.assertFalse(weak.should_compress_hygiene(_msgs(2)))
        strong = ContextCompressor(context_window=50)
        self.assertTrue(strong.should_compress_preflight(_msgs(5)))
        self.assertTrue(strong.should_compress_hygiene(_msgs(5)))


class TestChooseBoundary(unittest.TestCase):
    def test_short_history_kept_whole(self):
        c = ContextCompressor(keep_last=20)
        msgs = _msgs(3)
        self.assertEqual(c.choose_boundary(msgs), len(msgs))

    def test_tool_pair_not_split(self):
        msgs = [M.user("u1"), M.assistant("a1"),
               M.assistant(None, [M.tool_call("c1", "t", {})]),
               M.tool_result("c1", "t", "r"), M.assistant("a2")]
        c = ContextCompressor(keep_last=1)
        cut = c.choose_boundary(msgs)
        # 切点落在工具对内部时，整对划入保留侧
        spans = M.tool_pairs(msgs)
        for start, end in spans:
            self.assertFalse(start < cut <= end)


class TestCompress(unittest.TestCase):
    def test_skipped_below_threshold(self):
        c = ContextCompressor(context_window=100_000)
        res = c.compress(_msgs(2))
        self.assertFalse(res.happened)
        self.assertEqual(res.reason, "skipped")

    def test_compact_happens_with_summary(self):
        c = ContextCompressor(context_window=400, keep_last=2)
        res = c.compress(_msgs(12), reason="preflight")
        self.assertTrue(res.happened)
        self.assertEqual(res.strategy, "llm")
        self.assertIn("上下文摘要", res.summary)
        self.assertGreater(res.dropped, 0)
        self.assertGreaterEqual(res.kept, 1)

    def test_fallback_summarizer_on_exception(self):
        def boom(_msgs):
            raise ValueError("摘要器挂了")

        c = ContextCompressor(context_window=400, keep_last=2, summarizer=boom,
                              fallback_summarizer=lambda m: "兜底摘要")
        res = c.compress(_msgs(12))
        self.assertTrue(res.happened)
        self.assertEqual(res.strategy, "fallback")
        self.assertIn("兜底摘要", res.summary)

    def test_empty_summary_falls_back_to_default(self):
        c = ContextCompressor(context_window=400, keep_last=2, summarizer=lambda m: "   ")
        res = c.compress(_msgs(12))
        self.assertEqual(res.strategy, "fallback")
        self.assertGreater(len(res.messages), 0)

    def test_first_user_merged_no_double_user(self):
        c = ContextCompressor(context_window=400, keep_last=2)
        res = c.compress(_msgs(12))
        roles = [m["role"] for m in res.messages]
        for i in range(1, len(roles)):
            self.assertFalse(roles[i] == "user" and roles[i - 1] == "user")

    def test_on_pre_compress_flushed(self):
        c = ContextCompressor(context_window=400, keep_last=2)
        flushed = []
        res = c.compress(_msgs(12), on_pre_compress=lambda ms: flushed.append(len(ms)))
        self.assertTrue(res.memory_flushed)
        self.assertEqual(flushed, [len(_msgs(12))])

    def test_child_session_lineage(self):
        home = mk_home()
        store = SessionStore(home.sessions_db)
        c = ContextCompressor(context_window=400, keep_last=2)
        parent = store.create_session(title="父会话")
        res = c.compress(_msgs(12), reason="preflight", session_id=parent, session_store=store)
        self.assertIsNotNone(res.child_session_id)
        self.assertEqual(res.parent_session_id, parent)
        lineage = store.lineage(res.child_session_id)
        self.assertEqual(lineage["chain"][0], parent)
        cleanup_home(home)

    def test_history_ledger_recorded(self):
        c = ContextCompressor(context_window=400, keep_last=2)
        c.compress(_msgs(12))
        self.assertEqual(len(c.history), 1)
        self.assertEqual(c.history[0]["reason"], "preflight")


class TestDefaultSummarizer(unittest.TestCase):
    def test_roles_rendered(self):
        msgs = [M.user("用户问题"), M.assistant("助手答复"),
                M.assistant(None, [M.tool_call("calc", "calc", {})]),
                M.tool_result("calc", "calc", "结果")]
        text = default_summarizer(msgs)
        self.assertIn("用户", text)
        self.assertIn("助手", text)
        self.assertIn("调用工具", text)
        self.assertIn("工具结果", text)


if __name__ == "__main__":
    unittest.main()
