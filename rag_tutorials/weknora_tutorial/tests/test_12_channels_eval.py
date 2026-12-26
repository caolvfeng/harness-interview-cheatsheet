# -*- coding: utf-8 -*-
"""channels.py IM 渠道适配与路由；evalmetrics.py 十项离线评测指标。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import (  # noqa: E402
    CHANNELS, ChannelAdapter, ChannelRouter, HashEmbedding, HybridIndex,
    InboundMessage, MemoryStore, RagService, RetrievalConfig, ScriptedChatModel,
)
from mini_weknora import evalmetrics as em  # noqa: E402
from mini_weknora.errors import ValidationError  # noqa: E402


class TestChannels(unittest.TestCase):
    def test_channel_list_exact(self) -> None:
        self.assertEqual(
            CHANNELS,
            ("wecom", "feishu", "wechat", "dingtalk", "qqbot",
             "slack", "telegram", "mattermost", "yunzhijia"),
        )

    def test_inbound_defaults_and_normalize(self) -> None:
        msg = InboundMessage(channel="feishu", user_id="u1", text="你好")
        self.assertEqual(msg.raw, {})
        adapter = ChannelAdapter("feishu")
        m1 = adapter.normalize_inbound({"text": "你好", "open_id": "u1"})
        self.assertEqual((m1.channel, m1.user_id, m1.text), ("feishu", "u1", "你好"))
        m2 = adapter.normalize_inbound({"content": "正文", "user_id": "u2"})
        self.assertEqual((m2.text, m2.user_id), ("正文", "u2"))
        self.assertEqual(adapter.normalize_inbound({"text": "x"}).user_id, "unknown")

    def test_format_reply_styles(self) -> None:
        citations = [{"index": 1, "kb_id": "kb-1", "chunk_id": "chk-0001"}]
        md = ChannelAdapter("feishu").format_reply("答案", citations)
        self.assertIn("[1] kb-1 / chk-0001", md)
        plain = ChannelAdapter("wecom", style="plain").format_reply("答案", citations)
        self.assertEqual(plain, "答案 [#1]")
        card = ChannelAdapter("slack", style="card").format_reply("答案", citations)
        self.assertIn("**答案**", card)
        self.assertIn("- [1] chk-0001", card)

    def test_unknown_channel(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            ChannelAdapter("wechat-pay")
        self.assertIn("unknown channel", str(ctx.exception))


class TestChannelRouter(unittest.TestCase):
    def setUp(self) -> None:
        store = MemoryStore()
        self.tenant = store.create_tenant("t1")
        rag = RagService(store, HybridIndex(), HashEmbedding(), RetrievalConfig(), ScriptedChatModel())
        self.router = ChannelRouter(rag)
        self.router.register(ChannelAdapter("feishu"))

    def test_dispatch_creates_and_reuses_session(self) -> None:
        payload = {"channel": "feishu", "text": "第一轮", "user_id": "u9"}
        first = self.router.dispatch(self.tenant.id, payload)
        self.assertEqual(first["channel"], "feishu")
        self.assertIn("reply", first)
        self.router.dispatch(self.tenant.id, payload)
        self.assertEqual(len(self.router._session_map), 1)

    def test_dispatch_unknown_channel(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.router.dispatch(self.tenant.id, {"channel": "nope", "text": "x"})
        self.assertIn("no adapter registered", str(ctx.exception))


class TestRetrievalMetrics(unittest.TestCase):
    def test_recall_at_k(self) -> None:
        self.assertEqual(em.recall_at_k({"a", "b"}, ["a", "c", "b"], 2), 0.5)
        self.assertEqual(em.recall_at_k({"a"}, ["a"], 5), 1.0)
        self.assertEqual(em.recall_at_k(set(), ["a"], 2), 0.0)

    def test_mrr(self) -> None:
        self.assertEqual(em.mrr({"b"}, ["x", "b", "a"]), 0.5)
        self.assertEqual(em.mrr({"z"}, ["x", "y"]), 0.0)
        self.assertEqual(em.mrr({"a"}, []), 0.0)

    def test_citation_accuracy(self) -> None:
        preds = [{"chunk_id": "c1"}, {"chunk_id": "x"}]
        self.assertEqual(em.citation_accuracy(preds, {"c1"}), 0.5)
        self.assertEqual(em.citation_accuracy([], {"c1"}), 0.0)
        self.assertEqual(em.citation_accuracy([{"chunk_id": "c1"}], set()), 0.0)

    def test_faithfulness(self) -> None:
        self.assertEqual(em.faithfulness_proxy("the cat", ["the cat sat"]), 1.0)
        self.assertLess(em.faithfulness_proxy("cat dog", ["the cat sat"]), 1.0)
        self.assertEqual(em.faithfulness_proxy("", ["evidence"]), 0.0)

    def test_refusal_accuracy(self) -> None:
        self.assertEqual(em.refusal_accuracy([True, True, False], [True, False, False]), 2 / 3)
        self.assertEqual(em.refusal_accuracy([True, False], [True, False]), 1.0)
        self.assertEqual(em.refusal_accuracy([], []), 0.0)


class TestGenerationMetrics(unittest.TestCase):
    def test_bleu(self) -> None:
        self.assertEqual(em.bleu("the cat sat", "the cat sat"), 1.0)
        self.assertEqual(em.bleu("the cat sat on mat", "xyz qwerty 123"), 0.0)
        self.assertEqual(em.bleu("reference", ""), 0.0)

    def test_rouge_l(self) -> None:
        self.assertEqual(em.rouge_l("hello world", "hello world"), 1.0)
        self.assertEqual(em.rouge_l("abc", "xyz"), 0.0)
        self.assertEqual(
            round(em.rouge_l("a b c", "a c"), 6), round(em.rouge_l("a c", "a b c"), 6),
        )
        self.assertEqual(em.rouge_l("", "x"), 0.0)


class TestWikiAndAgentMetrics(unittest.TestCase):
    def test_wiki_coverage(self) -> None:
        pages = [{"title": "Alpha", "markdown": "Alpha body"}]
        self.assertEqual(em.wiki_coverage(["Alpha", "Ghost"], pages), 0.5)
        self.assertEqual(em.wiki_coverage([], [{"title": "x", "markdown": "y"}]), 0.0)

    def test_wiki_accuracy(self) -> None:
        self.assertEqual(em.wiki_accuracy(["禁止吸烟", "飞行"], "这里禁止吸烟"), 0.5)
        self.assertEqual(em.wiki_accuracy([], "source"), 0.0)

    def test_agent_tool_success(self) -> None:
        self.assertEqual(em.agent_tool_success([True, True, False]), 2 / 3)
        self.assertEqual(em.agent_tool_success([False, False]), 0.0)
        self.assertEqual(em.agent_tool_success([]), 0.0)


if __name__ == "__main__":
    unittest.main()
