# -*- coding: utf-8 -*-
"""catalog.py provider 目录 / 注册表 / 脚本模型 / failover；retrieval.py 查询理解到证据回答。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import (  # noqa: E402
    HashEmbedding, HybridIndex, IndexRecord, ModelRegistry, ModelRouter,
    PROVIDER_COUNT, PROVIDERS, MODEL_KINDS, ScriptedChatModel,
)
from mini_weknora import retrieval  # noqa: E402
from mini_weknora.errors import NotFoundError, ValidationError  # noqa: E402


class TestProviderCatalog(unittest.TestCase):
    def test_model_kinds_exact(self) -> None:
        self.assertEqual(MODEL_KINDS, ("chat", "embedding", "rerank", "asr", "vision"))

    def test_provider_count(self) -> None:
        self.assertEqual(PROVIDER_COUNT, 31)
        self.assertEqual(len(PROVIDERS), 31)

    def test_provider_ids_unique(self) -> None:
        ids = [p["id"] for p in PROVIDERS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_provider_fields(self) -> None:
        for p in PROVIDERS:
            self.assertIn("id", p)
            self.assertIn("name", p)
            self.assertIn("kinds", p)
            self.assertTrue(p["kinds"])

    def test_provider_kinds_subset(self) -> None:
        for p in PROVIDERS:
            self.assertTrue(set(p["kinds"]) <= set(MODEL_KINDS))


class TestModelRegistry(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = ModelRegistry()
        self.model = ScriptedChatModel("m1")
        self.reg.register("chat", "m1", model_obj=self.model)

    def test_get_by_name(self) -> None:
        self.assertIs(self.reg.get("chat", "m1"), self.model)

    def test_get_first_by_kind(self) -> None:
        self.assertIs(self.reg.get("chat"), self.model)

    def test_missing_name(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.reg.get("chat", "nope")
        self.assertIn("model nope not found", str(ctx.exception))

    def test_missing_kind(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.reg.get("embedding")
        self.assertIn("no model registered for kind embedding", str(ctx.exception))

    def test_bad_kind(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.reg.register("nope", "x")
        self.assertIn("unknown model kind", str(ctx.exception))

    def test_list_filter(self) -> None:
        self.assertEqual(len(self.reg.list("chat")), 1)
        self.assertEqual(self.reg.list("embedding"), [])


class TestScriptedChatModel(unittest.TestCase):
    def test_answer_with_evidence(self) -> None:
        m = ScriptedChatModel()
        self.assertEqual(m.respond("p", ["证据一"]), "基于检索到的资料：证据一")

    def test_fallback_when_no_evidence(self) -> None:
        self.assertEqual(
            ScriptedChatModel().respond("p"),
            "未在知识库中找到可支撑回答的资料。",
        )

    def test_stream_segments(self) -> None:
        m = ScriptedChatModel()
        segments = list(m.stream("p", ["第一句。第二句。"]))
        self.assertTrue(segments)
        self.assertTrue(all(s.endswith("。") for s in segments))


class _Broken:
    def respond(self, prompt: str, evidence=None) -> str:
        raise RuntimeError("down")


class TestModelRouter(unittest.TestCase):
    def test_default_chain(self) -> None:
        reg = ModelRegistry()
        reg.register("chat", "good", model_obj=ScriptedChatModel("good"))
        router = ModelRouter(reg)
        self.assertIn("证据", router.call("chat", "p", ["证据"]))

    def test_failover_to_healthy(self) -> None:
        reg = ModelRegistry()
        reg.register("chat", "broken", model_obj=_Broken())
        reg.register("chat", "good", model_obj=ScriptedChatModel("good"))
        router = ModelRouter(reg, failover={"chat": ["broken", "good"]})
        answer = router.call("chat", "p", ["证据"])
        self.assertIn("证据", answer)

    def test_usage_accumulated(self) -> None:
        reg = ModelRegistry()
        reg.register("chat", "good", model_obj=ScriptedChatModel("good"))
        router = ModelRouter(reg)
        router.call("chat", "p", ["证据"])
        router.call("chat", "p", ["证据"])
        self.assertEqual(router.usage[("chat", "good")], sum(router.usage.values()))
        self.assertGreater(router.usage[("chat", "good")], 0)

    def test_on_usage_callback(self) -> None:
        reg = ModelRegistry()
        reg.register("chat", "good", model_obj=ScriptedChatModel("good"))
        events = []
        router = ModelRouter(reg, on_usage=lambda k, n, t: events.append((k, n, t)))
        router.call("chat", "p", ["证据"])
        self.assertEqual(events[0][0], "chat")

    def test_all_fail_raises(self) -> None:
        reg = ModelRegistry()
        reg.register("chat", "broken", model_obj=_Broken())
        router = ModelRouter(reg)
        with self.assertRaises(ValidationError) as ctx:
            router.call("chat", "p")
        self.assertIn("all failover models for kind chat failed", str(ctx.exception))


class TestRetrievalConfig(unittest.TestCase):
    def test_defaults(self) -> None:
        cfg = retrieval.RetrievalConfig()
        self.assertEqual(cfg.top_k, 5)
        self.assertTrue(cfg.use_rerank)
        self.assertEqual(cfg.min_score, 0.0)
        self.assertEqual(cfg.rrf_k, 60)
        self.assertEqual(cfg.max_prompt_chars, 2000)

    def test_retrieved_chunk_defaults(self) -> None:
        h = retrieval.RetrievedChunk(chunk_id="c", kb_id="k", knowledge_id="d", text="x", score=1.0)
        self.assertEqual(h.metadata, {})
        self.assertEqual(h.parent_id, "")

    def test_query_plan_defaults(self) -> None:
        q = retrieval.QueryPlan(raw="问题")
        self.assertEqual(q.rewritten, "")
        self.assertEqual(q.keywords, [])
        self.assertEqual(q.expanded, "")


class TestUnderstandQuery(unittest.TestCase):
    def test_plain_query(self) -> None:
        plan = retrieval.understand_query("海豹价格")
        self.assertEqual(plan.raw, "海豹价格")
        self.assertEqual(plan.rewritten, "海豹价格")
        self.assertTrue(plan.keywords)

    def test_pronoun_rewrite_with_history(self) -> None:
        history = [{"role": "user", "content": "比亚迪海豹价格"}]
        plan = retrieval.understand_query("它多少钱", history)
        self.assertIn("比亚迪海豹价格", plan.rewritten)
        self.assertIn("它多少钱", plan.rewritten)

    def test_no_history_no_rewrite(self) -> None:
        plan = retrieval.understand_query("它多少钱")
        self.assertEqual(plan.rewritten, "它多少钱")

    def test_keywords_dedup(self) -> None:
        plan = retrieval.understand_query("价格 价格")
        self.assertEqual(len(plan.keywords), len(set(plan.keywords)))


def _index_with_one() -> HybridIndex:
    idx = HybridIndex()
    idx.add([IndexRecord(
        id="chk-0001", kb_id="kb-1", tenant_id="t1",
        vector=HashEmbedding().embed("比亚迪海豹价格"),
        text="比亚迪海豹售价约 20 万元", metadata={"knowledge_id": "doc-1"},
    )])
    return idx


class TestRetrieve(unittest.TestCase):
    def setUp(self) -> None:
        self.idx = _index_with_one()
        self.emb = HashEmbedding()
        self.cfg = retrieval.RetrievalConfig(top_k=3)

    def test_returns_chunks(self) -> None:
        plan = retrieval.understand_query("海豹价格")
        hits = retrieval.retrieve(self.idx, self.emb, plan, self.cfg)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].chunk_id, "chk-0001")

    def test_threshold_filters(self) -> None:
        plan = retrieval.understand_query("海豹价格")
        cfg = retrieval.RetrievalConfig(min_score=999.0)
        self.assertEqual(retrieval.retrieve(self.idx, self.emb, plan, cfg), [])

    def test_rerank_off(self) -> None:
        plan = retrieval.understand_query("海豹价格")
        cfg = retrieval.RetrievalConfig(use_rerank=False)
        self.assertTrue(retrieval.retrieve(self.idx, self.emb, plan, cfg))

    def test_rerank_keeps_equal_records_distinct(self) -> None:
        # 两条文本/元数据相同、仅 id 不同的记录：按位置回填重排分，互不串分、不塌缩。
        idx = HybridIndex()
        for rid in ("c1", "c2"):
            idx.add([IndexRecord(
                id=rid, kb_id="kb-1", tenant_id="t1",
                vector=HashEmbedding().embed("海豹价格"), text="海豹售价",
                metadata={"knowledge_id": "doc-" + rid},
            )])
        plan = retrieval.understand_query("海豹价格")
        hits = retrieval.retrieve(idx, self.emb, plan, retrieval.RetrievalConfig(use_rerank=True, top_k=5))
        self.assertEqual([h.chunk_id for h in hits], ["c1", "c2"])
        self.assertEqual([h.metadata["knowledge_id"] for h in hits], ["doc-c1", "doc-c2"])


class TestPromptCitations(unittest.TestCase):
    def _hits(self) -> list:
        return [
            retrieval.RetrievedChunk(chunk_id="c1", kb_id="k1", knowledge_id="d1", text="证据一", score=1.0),
            retrieval.RetrievedChunk(chunk_id="c2", kb_id="k1", knowledge_id="d1", text="证据二", score=1.0),
        ]

    def test_build_prompt_numbered(self) -> None:
        prompt = retrieval.build_prompt("问题", self._hits(), max_chars=500)
        self.assertIn("[1] 证据一", prompt)
        self.assertIn("[2] 证据二", prompt)
        self.assertIn("未找到相关资料", prompt)

    def test_build_prompt_truncates(self) -> None:
        prompt = retrieval.build_prompt("问题", self._hits(), max_chars=10)
        self.assertIn("[1]", prompt)
        self.assertNotIn("[2]", prompt)

    def test_citations_handle_format(self) -> None:
        citations = retrieval.format_citations(self._hits())
        self.assertEqual(citations[0]["handle"], "chunk://c1")
        self.assertEqual(citations[1]["handle"], "chunk://c2")
        self.assertEqual(citations[0]["index"], 1)
        self.assertEqual(citations[0]["doc_id"], "d1")

    def test_answer_refused_when_empty(self) -> None:
        res = retrieval.answer_with_evidence(ScriptedChatModel(), "q", [], retrieval.RetrievalConfig())
        self.assertTrue(res["refused"])
        self.assertEqual(res["used_chunks"], 0)
        self.assertEqual(res["citations"], [])

    def test_answer_with_respond(self) -> None:
        res = retrieval.answer_with_evidence(
            ScriptedChatModel(), "q", self._hits(), retrieval.RetrievalConfig(),
        )
        self.assertFalse(res["refused"])
        self.assertEqual(res["used_chunks"], 2)
        self.assertEqual(len(res["citations"]), 2)

    def test_bad_model_interface(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            retrieval.answer_with_evidence(object(), "q", self._hits(), retrieval.RetrievalConfig())
        self.assertIn("respond() or call()", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
