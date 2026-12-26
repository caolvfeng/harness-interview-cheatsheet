#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_llm_roles.py —— 覆盖 mini_lightrag.llm 的 ScriptedLLM 出队记账与 RoleLLM 四角色路由。

口径：
- 脚本形态：按角色分桶 dict / 共享 list / 单条 str；耗尽回空串且记账不抛；
- ``calls``、``token_usage``、``remaining`` 记账；未知角色固定文案；
- ``RoleLLM`` 路由计数、汇总用量、``summary`` 快照与后端取件。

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
    LLMRole,
    MODEL_ROUTES,
    ROLE_NAMES,
    RoleLLM,
    ScriptedLLM,
    default_role_llm,
    estimate_text_tokens,
)
from mini_lightrag.errors import QueryError  # noqa: E402


class TestScriptedLLMBuckets(unittest.TestCase):
    """按角色分桶出队。"""

    def test_per_role_queue_pop_in_order(self) -> None:
        llm = ScriptedLLM({
            LLMRole.EXTRACT: ["实体A", "实体B"],
            LLMRole.QUERY: ["答案Q"],
        })
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p1"), "实体A")
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p2"), "实体B")
        self.assertEqual(llm.complete(LLMRole.QUERY, "q1"), "答案Q")

    def test_role_string_value_normalized(self) -> None:
        llm = ScriptedLLM({LLMRole.KEYWORDS: ["关键词K"]})
        self.assertEqual(llm.complete("keywords", "kw prompt"), "关键词K")

    def test_exhausted_bucket_returns_empty(self) -> None:
        llm = ScriptedLLM({LLMRole.EXTRACT: ["唯一"]})
        llm.complete(LLMRole.EXTRACT, "p")
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p2"), "")

    def test_unknown_role_raises_fixed_message(self) -> None:
        llm = ScriptedLLM()
        with self.assertRaises(QueryError) as ctx:
            llm.complete("embedding", "p")
        self.assertEqual(str(ctx.exception), "unknown llm role: embedding")

    def test_calls_record_role_prompt_response(self) -> None:
        llm = ScriptedLLM({LLMRole.EXTRACT: ["响应X"]})
        llm.complete(LLMRole.EXTRACT, "抽取提示词", temperature=0.1)
        call = llm.calls[0]
        self.assertEqual(call["role"], "extract")
        self.assertEqual(call["prompt"], "抽取提示词")
        self.assertEqual(call["response"], "响应X")
        self.assertEqual(call["kwargs"], {"temperature": 0.1})

    def test_token_usage_accumulates(self) -> None:
        llm = ScriptedLLM({LLMRole.QUERY: ["回答一", "回答二"]})
        llm.complete(LLMRole.QUERY, "查询提示词")
        llm.complete(LLMRole.QUERY, "第二个提示词")
        self.assertEqual(llm.token_usage["calls"], 2)
        self.assertGreater(llm.token_usage["prompt_tokens"], 0)
        self.assertGreater(llm.token_usage["response_tokens"], 0)

    def test_remaining_property_counts(self) -> None:
        llm = ScriptedLLM({LLMRole.EXTRACT: ["a", "b"], LLMRole.QUERY: ["c"]})
        llm.complete(LLMRole.QUERY, "p")
        self.assertEqual(llm.remaining, {"extract": 2, "query": 0})

    def test_remaining_is_property(self) -> None:
        self.assertIsInstance(ScriptedLLM.remaining, property)


class TestScriptedLLMShapes(unittest.TestCase):
    """脚本形态：共享 list、单条 str。"""

    def test_list_script_shared_across_roles(self) -> None:
        llm = ScriptedLLM(["one", "two"])
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p"), "one")
        self.assertEqual(llm.complete(LLMRole.QUERY, "p"), "two")

    def test_single_string_reused_every_call(self) -> None:
        llm = ScriptedLLM("固定响应")
        self.assertEqual(llm.complete(LLMRole.EXTRACT, "p"), "固定响应")
        self.assertEqual(llm.complete(LLMRole.QUERY, "p"), "固定响应")
        self.assertEqual(llm.calls[0]["response"], llm.calls[1]["response"])

    def test_no_script_returns_empty_and_records(self) -> None:
        llm = ScriptedLLM()
        self.assertEqual(llm.complete(LLMRole.VLM, "图片"), "")
        self.assertEqual(llm.token_usage["calls"], 1)

    def test_model_label_default(self) -> None:
        self.assertEqual(ScriptedLLM().model_label, "scripted-model")


class TestRoleLLMRouting(unittest.TestCase):
    """四角色路由计数与汇总。"""

    def _make(self) -> RoleLLM:
        return RoleLLM(
            extract=ScriptedLLM({LLMRole.EXTRACT: ["e1", "e2"]}),
            query=ScriptedLLM({LLMRole.QUERY: ["q1"]}),
            keywords=ScriptedLLM({LLMRole.KEYWORDS: ["k1"]}),
            vlm=ScriptedLLM({LLMRole.VLM: []}),
        )

    def test_routes_count_per_role(self) -> None:
        llm = self._make()
        llm.complete(LLMRole.EXTRACT, "p")
        llm.complete(LLMRole.EXTRACT, "p")
        llm.complete(LLMRole.QUERY, "p")
        llm.complete(LLMRole.KEYWORDS, "p")
        self.assertEqual(llm.routes, {"extract": 2, "query": 1, "keywords": 1, "vlm": 0})

    def test_backend_returns_role_scripted(self) -> None:
        llm = self._make()
        self.assertIsInstance(llm.backend(LLMRole.EXTRACT), ScriptedLLM)
        self.assertEqual(llm.backend("query").complete(LLMRole.QUERY, "p"), "q1")

    def test_token_usage_aggregated(self) -> None:
        llm = self._make()
        llm.complete(LLMRole.EXTRACT, "抽取提示词")
        llm.complete(LLMRole.QUERY, "查询提示词")
        self.assertEqual(llm.token_usage["calls"], 2)
        self.assertGreater(llm.token_usage["prompt_tokens"], 0)

    def test_summary_sorted_keys(self) -> None:
        llm = self._make()
        summary = llm.summary()
        self.assertEqual(list(summary.keys()), ["routes", "model_routes", "token_usage"])
        self.assertEqual(list(summary["routes"].keys()), ["extract", "keywords", "query", "vlm"])

    def test_summary_model_routes_aligned(self) -> None:
        llm = self._make()
        self.assertEqual(llm.summary()["model_routes"], MODEL_ROUTES)

    def test_unknown_role_raises(self) -> None:
        llm = self._make()
        with self.assertRaises(QueryError) as ctx:
            llm.complete("embedding", "p")
        self.assertEqual(str(ctx.exception), "unknown llm role: embedding")

    def test_default_role_llm_is_role_llm(self) -> None:
        llm = default_role_llm()
        self.assertIsInstance(llm, RoleLLM)
        self.assertEqual(llm.complete(LLMRole.QUERY, "p"), "")


class TestRoleTables(unittest.TestCase):
    """角色注册表与 token 估算委托。"""

    def test_model_routes_four_entries(self) -> None:
        self.assertEqual(len(MODEL_ROUTES), 4)
        self.assertEqual(MODEL_ROUTES["extract"], "scripted-extract-model")

    def test_role_names_mapping(self) -> None:
        self.assertEqual(len(ROLE_NAMES), 4)
        self.assertIs(ROLE_NAMES["vlm"], LLMRole.VLM)

    def test_estimate_text_tokens_delegates(self) -> None:
        self.assertEqual(estimate_text_tokens("中文"), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
