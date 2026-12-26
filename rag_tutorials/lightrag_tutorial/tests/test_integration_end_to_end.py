#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_integration_end_to_end.py —— 端到端集成：导入 → 五模式查询 → 删除一致性 → 重插。

口径：
- 完整链路跑通：分块 → 抽取 → 归并 → 建图 → 画像 → 向量 → 查询；
- 脚本耗尽后的降级行为；冲突反例（重复 doc_id 后总状态不变）；
- 空库拒答。全部离线，仅用 unittest 标准库，语料来自 ``demos/_support.py``。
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
    LLMRole,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
)
from mini_lightrag.errors import ConflictError  # noqa: E402


class TestEndToEndCycle(unittest.TestCase):
    """导入 → 查询 → 删除 → 重插全链路。"""

    def setUp(self) -> None:
        self.engine, self.stats = S.build_engine()

    def test_corpus_has_four_docs(self) -> None:
        self.assertEqual(len(S.CORPUS), 4)

    def test_import_baseline_astats(self) -> None:
        stats = self.engine.astats()
        self.assertEqual((stats["documents"], stats["chunks"]), (4, 4))
        self.assertEqual((stats["entities"], stats["relations"]), (13, 11))

    def test_all_modes_query_return_context(self) -> None:
        for mode in ["naive", "local", "global", "hybrid", "mix"]:
            with self.subTest(mode=mode):
                result = self.engine.query("星舟物流 冷链 专线", QueryParam(mode=mode, top_k=10))
                self.assertFalse(result.insufficient)
                self.assertTrue(result.context.contexts)
                self.assertEqual(result.mode, mode)

    def test_query_answer_uses_script(self) -> None:
        result = self.engine.query("冷链专线")
        self.assertEqual(result.answer, S.QUERY_ANSWER)

    def test_context_sources_align_with_cost(self) -> None:
        result = self.engine.query("星舟物流", QueryParam(mode="local"))
        self.assertEqual(len(result.sources), len(result.context.contexts))

    def test_delete_then_shared_entity_preserved(self) -> None:
        self.engine.delete_doc("doc-b")
        self.assertIsNotNone(self.engine.graph.get_node("冷藏车厢"))
        self.assertIsNone(self.engine.graph.get_node("华南冷链专线"))

    def test_delete_partial_counts(self) -> None:
        self.engine.delete_doc("doc-b")
        stats = self.engine.astats()
        self.assertEqual(stats["documents"], 3)
        self.assertLess(stats["entities"], 13)

    def test_reinsert_after_delete(self) -> None:
        engine, _ = S.build_engine()
        engine.delete_doc("doc-b")
        engine.llm._backends["extract"] = ScriptedLLM(
            {LLMRole.EXTRACT: [S.EXTRACT_BY_DOC["doc-b"]]}
        )
        engine.insert([{"doc_id": "doc-b", "text": S.CORPUS[1]["text"]}])
        stats = engine.astats()
        self.assertEqual(stats["documents"], 4)
        self.assertEqual(stats["entities"], 13)
        self.assertEqual(stats["relations"], 11)

    def test_full_cycle_back_to_empty(self) -> None:
        for doc in S.CORPUS:
            self.engine.delete_doc(doc["doc_id"])
        stats = self.engine.astats()
        self.assertEqual(stats["documents"], 0)
        self.assertEqual(stats["vectors"], 0)


class TestDegradation(unittest.TestCase):
    """脚本耗尽与空脚本降级行为。"""

    def test_exhausted_query_script_falls_back(self) -> None:
        engine, _ = S.build_engine()
        engine.llm = RoleLLM(query=ScriptedLLM({LLMRole.QUERY: []}))
        result = engine.query("星舟物流 冷链")
        self.assertFalse(result.insufficient)
        self.assertTrue(result.answer.startswith("基于 "))
        self.assertIn("星舟物流 冷链", result.answer)

    def test_exhausted_scripted_llm_returns_empty(self) -> None:
        llm = ScriptedLLM({LLMRole.EXTRACT: ["only"]})
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p"), "only")
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p2"), "")

    def test_empty_engine_insufficient(self) -> None:
        empty, _ = S.build_engine(docs=[])
        result = empty.query("任意问题")
        self.assertTrue(result.insufficient)
        self.assertEqual(result.answer, "证据不足：上下文中没有可依据的材料。")


class TestConflictCounterexample(unittest.TestCase):
    """反例：冲突失败后总状态保持不变。"""

    def test_duplicate_insert_keeps_state(self) -> None:
        engine, _ = S.build_engine()
        before = engine.astats()
        with self.assertRaises(ConflictError):
            engine.insert([{"doc_id": "doc-c", "text": "重复内容 不应进入图谱"}])
        after = engine.astats()
        self.assertEqual(before["documents"], after["documents"])
        self.assertEqual(before["entities"], after["entities"])
        self.assertEqual(before["relations"], after["relations"])

    def test_conflict_doc_status_still_processed(self) -> None:
        engine, _ = S.build_engine()
        try:
            engine.insert([{"doc_id": "doc-c", "text": "重复"}])
        except ConflictError:
            pass
        self.assertEqual(engine.docstatus.get_status("doc-c")["status"], "processed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
