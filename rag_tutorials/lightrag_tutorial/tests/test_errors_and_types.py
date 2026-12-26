#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_errors_and_types.py —— 覆盖 mini_lightrag.errors 异常族与 mini_lightrag.types 数据类型口径。

口径：
- 7 个异常类的层级、机器码 code、HTTP 风格 status 与固定文案；
- ``error_from_dict`` 按类名还原、未知码回落基类；
- ``QueryParam`` 默认值（mode="mix"、top_k=5、max_total_tokens=1200）；
- ``estimate_tokens`` 中英文混合边界；``DocStatus`` 四成员枚举。

全部离线，仅用 unittest 标准库，不依赖 demos 下的具体脚本。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from mini_lightrag import (  # noqa: E402
    ConflictError,
    DocStatus,
    ERROR_REGISTRY,
    ExtractionError,
    IngestStats,
    LightRAGError,
    NotFoundError,
    QueryCost,
    QueryError,
    QueryParam,
    SourceKind,
    StorageError,
    ValidationError,
    as_dict,
    error_from_dict,
    estimate_tokens,
)


class TestExceptionHierarchy(unittest.TestCase):
    """异常类层级、code/status 与注册表口径。"""

    def test_hierarchy_and_registry(self) -> None:
        self.assertTrue(issubclass(LightRAGError, Exception))
        for cls in (
            ValidationError,
            NotFoundError,
            StorageError,
            ExtractionError,
            QueryError,
            ConflictError,
        ):
            self.assertTrue(issubclass(cls, LightRAGError), cls.__name__)
            self.assertIsNot(cls, LightRAGError)
        self.assertEqual(len(ERROR_REGISTRY), 7)
        self.assertIs(ERROR_REGISTRY["ValidationError"], ValidationError)
        self.assertIs(ERROR_REGISTRY["NotFoundError"], NotFoundError)
        self.assertIs(ERROR_REGISTRY["ConflictError"], ConflictError)

    def test_root_default_code_status(self) -> None:
        exc = LightRAGError("root")
        self.assertEqual((exc.code, exc.status), ("lightrag_error", 500))

    def test_subclass_code_status_table(self) -> None:
        table = {
            ValidationError: ("validation_error", 400),
            NotFoundError: ("not_found", 404),
            StorageError: ("storage_error", 500),
            ExtractionError: ("extraction_error", 422),
            QueryError: ("query_error", 400),
            ConflictError: ("conflict", 409),
        }
        for cls, (code, status) in table.items():
            self.assertEqual((cls.code, cls.status), (code, status), cls.__name__)

    def test_message_and_str(self) -> None:
        exc = ValidationError("固定文案占位")
        self.assertEqual(exc.message, "固定文案占位")
        self.assertEqual(str(exc), "固定文案占位")

    def test_details_default_empty_and_copied(self) -> None:
        exc = LightRAGError("x")
        self.assertEqual(exc.details, {})
        payload = {"k": 1}
        other = LightRAGError("y", details=payload)
        payload["k"] = 99
        self.assertEqual(other.details, {"k": 1})

    def test_to_dict_payload_keys(self) -> None:
        exc = ConflictError("document already exists: doc-a", details={"doc_id": "doc-a"})
        payload = exc.to_dict()
        self.assertEqual(set(payload.keys()), {"code", "message", "status", "details"})
        self.assertEqual(payload["code"], "conflict")
        self.assertEqual(payload["status"], 409)


class TestErrorFromDict(unittest.TestCase):
    """API 错误响应体还原口径。"""

    def test_restores_named_class(self) -> None:
        exc = error_from_dict({"code": "ValidationError", "message": "bad", "details": {"a": 1}})
        self.assertIsInstance(exc, ValidationError)
        self.assertEqual(exc.status, 400)
        self.assertEqual(exc.details, {"a": 1})

    def test_unknown_code_falls_back_to_root(self) -> None:
        exc = error_from_dict({"code": "validation_error", "message": "未知机器码"})
        self.assertIsInstance(exc, LightRAGError)
        self.assertNotIsInstance(exc, ValidationError)

    def test_missing_message_and_details_copy(self) -> None:
        exc = error_from_dict({})
        self.assertEqual(exc.message, "")
        self.assertIsInstance(exc, LightRAGError)
        payload = {"k": "v"}
        exc2 = error_from_dict({"code": "NotFoundError", "message": "x", "details": payload})
        payload["k"] = "changed"
        self.assertEqual(exc2.details, {"k": "v"})


class TestQueryParamDefaults(unittest.TestCase):
    """查询参数默认值，与真实侧 ``QueryParam`` 口径对齐。"""

    def test_default_mode_is_mix(self) -> None:
        self.assertEqual(QueryParam().mode, "mix")

    def test_default_top_k(self) -> None:
        self.assertEqual(QueryParam().top_k, 5)

    def test_default_max_total_tokens(self) -> None:
        self.assertEqual(QueryParam().max_total_tokens, 1200)

    def test_default_include_flags(self) -> None:
        p = QueryParam()
        self.assertTrue(p.include_entities)
        self.assertTrue(p.include_relations)
        self.assertTrue(p.include_chunks)

    def test_default_min_score(self) -> None:
        self.assertEqual(QueryParam().min_score, 0.0)


class TestEstimateTokens(unittest.TestCase):
    """教学 token 估算：中文按 1 字、英文数字按 4 字符，空串为 0。"""

    def test_empty_text_is_zero(self) -> None:
        self.assertEqual(estimate_tokens(""), 0)

    def test_cjk_counted_one_each(self) -> None:
        self.assertEqual(estimate_tokens("中文"), 2)

    def test_ascii_divided_by_four_with_floor(self) -> None:
        self.assertEqual(estimate_tokens("abcdefgh"), 2)

    def test_mixed_cjk_and_ascii(self) -> None:
        self.assertEqual(estimate_tokens("中文abcdefgh"), 4)

    def test_ascii_below_one_token_clamped_to_one(self) -> None:
        self.assertEqual(estimate_tokens("ab"), 1)


class TestTypeEnumsAndDataclasses(unittest.TestCase):
    """枚举成员与数据类默认值口径。"""

    def test_doc_status_four_members(self) -> None:
        self.assertEqual(
            [s.value for s in DocStatus],
            ["pending", "processing", "processed", "failed"],
        )

    def test_source_kind_three_members(self) -> None:
        self.assertEqual(
            [s.value for s in SourceKind],
            ["entity", "relation", "chunk"],
        )

    def test_ingest_stats_defaults_zero(self) -> None:
        stats = IngestStats()
        self.assertEqual(
            (stats.documents, stats.chunks, stats.entities, stats.relations, stats.errors),
            (0, 0, 0, 0, 0),
        )

    def test_query_cost_defaults_zero(self) -> None:
        cost = QueryCost()
        self.assertEqual(
            (cost.prompt_tokens, cost.response_tokens, cost.llm_calls,
             cost.entities_hit, cost.relations_hit, cost.chunks_hit),
            (0, 0, 0, 0, 0, 0),
        )

    def test_as_dict_dataclass_and_plain(self) -> None:
        stats = IngestStats(documents=3, chunks=3)
        self.assertEqual(as_dict(stats), {"documents": 3, "chunks": 3, "entities": 0,
                                          "relations": 0, "errors": 0})
        self.assertEqual(as_dict({"a": 1}), {"a": 1})


if __name__ == "__main__":
    unittest.main(verbosity=2)
