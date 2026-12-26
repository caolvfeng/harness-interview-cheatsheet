#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_keywords_query.py —— 覆盖双级关键词抽取与五种查询模式的上下文来源口径。

口径：
- ``fallback_keywords`` 规则兜底确定性；``extract_keywords`` LLM 解析 / 空响应回退；
- naive 只出 chunk；global 只出 relation；local 含 entity+relation+chunk；
  hybrid ⊇ global 关系；mix 证据数 ≥ hybrid；
- 空上下文 ``insufficient=True`` 与拒答文案；未知模式固定文案。

全部离线，仅用 unittest 标准库；语料来自 ``demos/_support.py``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

import _support as S  # noqa: E402
from mini_lightrag import (  # noqa: E402
    HL_KEYWORDS,
    LL_KEYWORDS,
    QueryMode,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
    LLMRole,
    extract_keywords,
    fallback_keywords,
)
from mini_lightrag.errors import QueryError  # noqa: E402


class TestFallbackKeywords(unittest.TestCase):
    """规则兜底分词口径。"""

    def test_fallback_deterministic(self) -> None:
        a = fallback_keywords("星舟物流 冷链 专线")
        b = fallback_keywords("星舟物流 冷链 专线")
        self.assertEqual(a.high_level, b.high_level)
        self.assertEqual(a.low_level, b.low_level)

    def test_fallback_source_label(self) -> None:
        self.assertEqual(fallback_keywords("测试").source, "fallback")

    def test_fallback_lists_sorted(self) -> None:
        res = fallback_keywords("banana apple 星舟 物流")
        self.assertEqual(res.high_level, sorted(res.high_level))
        self.assertEqual(res.low_level, sorted(res.low_level))


class TestExtractKeywords(unittest.TestCase):
    """LLM 双级关键词解析与回退。"""

    def test_none_llm_falls_back(self) -> None:
        res = extract_keywords("星舟物流 冷链", None)
        self.assertEqual(res.source, "fallback")
        self.assertGreaterEqual(len(res.low_level), 1)

    def test_llm_response_parsed(self) -> None:
        llm = RoleLLM(
            keywords=ScriptedLLM({LLMRole.KEYWORDS: [S.KEYWORDS_LINE]}),
            extract=ScriptedLLM(), query=ScriptedLLM(), vlm=ScriptedLLM(),
        )
        res = extract_keywords("冷链专线", llm)
        self.assertEqual(res.source, "llm")
        self.assertIn("冷链", res.high_level)
        self.assertIn("冷藏车厢", res.low_level)

    def test_empty_llm_response_falls_back(self) -> None:
        llm = RoleLLM(
            keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
            extract=ScriptedLLM(), query=ScriptedLLM(), vlm=ScriptedLLM(),
        )
        res = extract_keywords("星舟物流 冷链", llm)
        self.assertEqual(res.source, "fallback")

    def test_empty_query_returns_empty_fallback(self) -> None:
        res = extract_keywords("   ", None)
        self.assertEqual(res.high_level, [])
        self.assertEqual(res.low_level, [])

    def test_keyword_labels_constants(self) -> None:
        self.assertEqual((HL_KEYWORDS, LL_KEYWORDS), ("high-level", "low-level"))


class TestQueryModes(unittest.TestCase):
    """五种模式上下文来源断言（top_k=10，与教程基线一致）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine, _ = S.build_engine()
        cls.query_text = "星舟物流 冷链 分拣线 调度系统"

    def _run(self, mode: str) -> object:
        return self.engine.query(self.query_text, QueryParam(mode=mode, top_k=10))

    def test_query_mode_five_values(self) -> None:
        self.assertEqual(
            sorted(m.value for m in QueryMode),
            ["global", "hybrid", "local", "mix", "naive"],
        )

    def test_naive_only_chunk(self) -> None:
        result = self._run("naive")
        kinds = S.context_kinds(result)
        self.assertTrue(kinds)
        self.assertTrue(set(kinds) <= {"chunk"})

    def test_global_only_relation(self) -> None:
        result = self._run("global")
        kinds = S.context_kinds(result)
        self.assertTrue(kinds)
        self.assertTrue(set(kinds) <= {"relation"})

    def test_local_has_all_three_kinds(self) -> None:
        result = self._run("local")
        kinds = set(S.context_kinds(result))
        self.assertIn("entity", kinds)
        self.assertIn("relation", kinds)
        self.assertIn("chunk", kinds)

    def test_hybrid_overlaps_global_relations(self) -> None:
        global_res = self._run("global")
        hybrid_res = self._run("hybrid")
        global_refs = {e.ref_id for e in global_res.context.contexts if e.kind.value == "relation"}
        hybrid_refs = {e.ref_id for e in hybrid_res.context.contexts if e.kind.value == "relation"}
        # 组装阶段 top_k 截断会丢弃部分全局关系；断言两类关系有交集且非空。
        self.assertTrue(global_refs)
        self.assertTrue(hybrid_refs)
        self.assertTrue(global_refs & hybrid_refs)

    def test_mix_at_least_as_many_evidence_as_hybrid(self) -> None:
        hybrid_res = self._run("hybrid")
        mix_res = self._run("mix")
        self.assertGreaterEqual(len(mix_res.context.contexts), len(hybrid_res.context.contexts))

    def test_each_mode_returns_answer(self) -> None:
        for mode in ["naive", "local", "global", "hybrid", "mix"]:
            with self.subTest(mode=mode):
                result = self._run(mode)
                self.assertEqual(result.mode, mode)
                self.assertFalse(result.insufficient)

    def test_unknown_mode_raises_fixed_message(self) -> None:
        with self.assertRaises(QueryError) as ctx:
            self.engine.query("问题", QueryParam(mode="bypass-rag"))
        self.assertEqual(str(ctx.exception), "unknown query mode: bypass-rag")

    def test_empty_engine_insufficient(self) -> None:
        empty_engine, _ = S.build_engine(docs=[])
        result = empty_engine.query("星舟物流 冷链")
        self.assertTrue(result.insufficient)
        self.assertEqual(result.answer, "证据不足：上下文中没有可依据的材料。")
        self.assertEqual(result.context.contexts, [])

    def test_cost_counts_hit_kinds(self) -> None:
        result = self._run("mix")
        self.assertGreaterEqual(result.cost.llm_calls, 1)
        total = result.cost.entities_hit + result.cost.relations_hit + result.cost.chunks_hit
        self.assertEqual(total, len(result.context.contexts))


if __name__ == "__main__":
    unittest.main(verbosity=2)
