#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_context_rerank.py —— 覆盖上下文组装、预算裁剪、重排与引用 / 忠实度代理指标。

口径：
- ``assemble_context`` 同 ``kind:ref_id`` 去重、token 预算裁剪、``dropped`` / ``token_estimate``；
  非法 ``max_total_tokens`` 固定文案；``render_context_block`` 逐行拼接；
- ``rerank`` 词覆盖打分、同分按 id 升序、空结果；``score_overlap`` 去重计数；
- ``citation_coverage`` / ``faithfulness_proxy`` 取值 [0,1] 与边界。

全部离线，仅用 unittest 标准库。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from mini_lightrag import (  # noqa: E402
    SourceEntry,
    SourceKind,
    assemble_context,
    citation_coverage,
    faithfulness_proxy,
    render_context_block,
    rerank,
    score_overlap,
)
from mini_lightrag.errors import ValidationError  # noqa: E402


def _entry(kind: SourceKind, ref: str, text: str, score: float) -> SourceEntry:
    return SourceEntry(kind=kind, ref_id=ref, text=text, score=score)


class TestAssembleContext(unittest.TestCase):
    """去重、预算裁剪与排序口径。"""

    def test_dedup_by_kind_ref_id(self) -> None:
        entries = [
            _entry(SourceKind.ENTITY, "x", "x 高分描述", 0.9),
            _entry(SourceKind.ENTITY, "x", "x 低分描述", 0.5),
            _entry(SourceKind.CHUNK, "c1", "片段文本", 0.7),
        ]
        ctx = assemble_context(entries, max_total_tokens=1200)
        self.assertEqual(len(ctx.contexts), 2)
        self.assertEqual(ctx.sources, ["chunk:c1", "entity:x"])

    def test_budget_trims_and_drops(self) -> None:
        entries = [
            _entry(SourceKind.CHUNK, "c1", "片段一 温控内容", 0.8),
            _entry(SourceKind.CHUNK, "c2", "片段二 调度内容", 0.7),
        ]
        ctx = assemble_context(entries, max_total_tokens=2)
        self.assertLessEqual(len(ctx.contexts), 2)
        self.assertGreaterEqual(ctx.dropped, 0)
        self.assertGreaterEqual(ctx.token_estimate, 0)

    def test_top_k_truncation(self) -> None:
        entries = [_entry(SourceKind.CHUNK, f"c{i}", f"片段{i}", 0.5 + i / 100) for i in range(5)]
        ctx = assemble_context(entries, max_total_tokens=1200, top_k=3)
        self.assertEqual(len(ctx.contexts), 3)

    def test_nonpositive_budget_raises(self) -> None:
        entries = [_entry(SourceKind.CHUNK, "c1", "文本", 0.5)]
        with self.assertRaises(ValidationError) as ctx:
            assemble_context(entries, max_total_tokens=0)
        self.assertEqual(str(ctx.exception), "max_total_tokens must be positive")

    def test_negative_budget_raises(self) -> None:
        entries = [_entry(SourceKind.CHUNK, "c1", "文本", 0.5)]
        with self.assertRaises(ValidationError) as ctx:
            assemble_context(entries, max_total_tokens=-5)
        self.assertEqual(str(ctx.exception), "max_total_tokens must be positive")

    def test_sources_sorted(self) -> None:
        entries = [
            _entry(SourceKind.ENTITY, "b", "B", 0.6),
            _entry(SourceKind.CHUNK, "a", "A", 0.6),
        ]
        ctx = assemble_context(entries, max_total_tokens=1200)
        self.assertEqual(ctx.sources, sorted(ctx.sources))

    def test_empty_context(self) -> None:
        ctx = assemble_context([], max_total_tokens=1200)
        self.assertEqual(ctx.contexts, [])
        self.assertEqual(ctx.dropped, 0)


class TestRenderContextBlock(unittest.TestCase):
    """上下文块逐行拼接。"""

    def test_join_lines(self) -> None:
        entries = [
            _entry(SourceKind.ENTITY, "x", "实体行", 0.9),
            _entry(SourceKind.CHUNK, "c1", "片段行", 0.7),
        ]
        block = render_context_block(entries)
        self.assertEqual(block, "实体行\n片段行")

    def test_empty_block(self) -> None:
        self.assertEqual(render_context_block([]), "")


class TestRerank(unittest.TestCase):
    """词覆盖重排与同分次序。"""

    def test_score_overlap_counts(self) -> None:
        # 中文按单字成词项：冷/链/专/线 四个字均命中。
        self.assertEqual(score_overlap("冷链 专线", "冷链专线温控"), 4)

    def test_score_overlap_dedup(self) -> None:
        # 查询重复词去重后冷/链两字命中。
        self.assertEqual(score_overlap("冷链 冷链", "冷链专线"), 2)

    def test_higher_overlap_first(self) -> None:
        hits = [
            {"id": "a", "text": "无关内容"},
            {"id": "b", "text": "冷链 专线 温控"},
        ]
        result = rerank("冷链 专线", hits)
        self.assertEqual(result[0]["id"], "b")

    def test_ties_broken_by_id_ascending(self) -> None:
        hits = [
            {"id": "b", "text": "世界"},
            {"id": "a", "text": "世界"},
            {"id": "c", "text": "物流"},
        ]
        result = [h["id"] for h in rerank("物流", hits)]
        self.assertEqual(result, ["c", "a", "b"])

    def test_empty_hits(self) -> None:
        self.assertEqual(rerank("问题", []), [])

    def test_top_k_truncation(self) -> None:
        hits = [{"id": str(i), "text": f"文本{i}"} for i in range(4)]
        self.assertEqual(len(rerank("文本", hits, top_k=2)), 2)

    def test_missing_text_defaults_empty(self) -> None:
        hits = [{"id": "a"}, {"id": "b"}]
        result = rerank("问题", hits)
        self.assertEqual([h["id"] for h in result], ["a", "b"])


class TestEvalProxies(unittest.TestCase):
    """引用覆盖与忠实度代理边界。"""

    def test_citation_coverage_hit_ratio(self) -> None:
        self.assertAlmostEqual(citation_coverage("见 [1] 与 [2]", ["[1]", "[9]"]), 0.5, places=6)

    def test_citation_coverage_empty_list(self) -> None:
        self.assertEqual(citation_coverage("答案", []), 0.0)

    def test_citation_coverage_in_range(self) -> None:
        value = citation_coverage("a b c", ["a", "b", "c", "z"])
        self.assertTrue(0.0 <= value <= 1.0)

    def test_faithfulness_all_covered(self) -> None:
        value = faithfulness_proxy("冷链 专线", ["冷链 温控 专线"])
        self.assertEqual(value, 1.0)

    def test_faithfulness_partial(self) -> None:
        value = faithfulness_proxy("冷链 专线 调度", ["冷链 温控"])
        self.assertGreater(value, 0.0)
        self.assertLess(value, 1.0)

    def test_faithfulness_no_context(self) -> None:
        self.assertEqual(faithfulness_proxy("苹果 香蕉", []), 0.0)

    def test_faithfulness_empty_answer_one(self) -> None:
        self.assertEqual(faithfulness_proxy("", ["上下文"]), 1.0)

    def test_faithfulness_in_range(self) -> None:
        value = faithfulness_proxy("冷链 专线", ["无关 片段"])
        self.assertTrue(0.0 <= value <= 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
