# -*- coding: utf-8 -*-
"""test_01_errors.py —— errors.py 异常层级、机器码、固定文案与 error_from_dict 回放。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import (  # noqa: E402
    ERROR_REGISTRY,
    CacheKeyError,
    EvaluatorTimeoutError,
    GateError,
    JudgeScriptExhausted,
    MetricExecutionError,
    MissingColumnError,
    RagasError,
    SynthesizerError,
    ValidationError,
    error_from_dict,
)


class TestExceptionHierarchy(unittest.TestCase):
    """异常类继承链与机器码 code。"""

    def test_base_is_exception_subclass(self) -> None:
        self.assertTrue(issubclass(RagasError, Exception))

    def test_validation_chain(self) -> None:
        self.assertTrue(issubclass(ValidationError, RagasError))
        self.assertTrue(issubclass(MissingColumnError, ValidationError))

    def test_leaf_codes(self) -> None:
        self.assertEqual(ValidationError.code, "validation_error")
        self.assertEqual(MissingColumnError.code, "missing_column_error")
        self.assertEqual(MetricExecutionError.code, "metric_execution_error")
        self.assertEqual(EvaluatorTimeoutError.code, "evaluator_timeout_error")
        self.assertEqual(JudgeScriptExhausted.code, "judge_script_exhausted")
        self.assertEqual(GateError.code, "gate_error")
        self.assertEqual(SynthesizerError.code, "synthesizer_error")
        self.assertEqual(CacheKeyError.code, "cache_key_error")

    def test_all_leaves_are_ragas_errors(self) -> None:
        for cls in (ValidationError, MissingColumnError, MetricExecutionError,
                     EvaluatorTimeoutError, JudgeScriptExhausted, GateError,
                     SynthesizerError, CacheKeyError):
            with self.subTest(cls=cls.__name__):
                self.assertTrue(issubclass(cls, RagasError))

    def test_registry_matches_class_names(self) -> None:
        self.assertEqual(
            set(ERROR_REGISTRY.keys()),
            {
                "RagasError", "ValidationError", "MissingColumnError",
                "MetricExecutionError", "EvaluatorTimeoutError", "JudgeScriptExhausted",
                "GateError", "SynthesizerError", "CacheKeyError",
            },
        )
        for name, cls in ERROR_REGISTRY.items():
            self.assertEqual(cls.__name__, name)


class TestExceptionPayload(unittest.TestCase):
    """消息、details 与序列化口径。"""

    def test_base_message_and_details(self) -> None:
        err = RagasError("boom", details={"k": "v"})
        self.assertEqual(err.message, "boom")
        self.assertEqual(err.details, {"k": "v"})
        self.assertEqual(str(err), "boom")

    def test_default_details_is_dict(self) -> None:
        err = RagasError("x")
        self.assertEqual(err.details, {})

    def test_to_dict(self) -> None:
        err = RagasError("x", details={"a": 1})
        self.assertEqual(
            err.to_dict(),
            {"code": "ragas_error", "message": "x", "details": {"a": 1}},
        )

    def test_missing_column_message_contains_names(self) -> None:
        err = MissingColumnError(["response", "reference"])
        self.assertEqual(err.missing, ["response", "reference"])
        self.assertIn("response", str(err))
        self.assertIn("reference", str(err))
        self.assertEqual(str(err), "missing required columns: response, reference")

    def test_missing_column_is_validation_error(self) -> None:
        self.assertIsInstance(MissingColumnError(["x"]), ValidationError)

    def test_details_do_not_join_message(self) -> None:
        err = RagasError("plain", details={"secret": "leak?"})
        self.assertNotIn("leak", str(err))


class TestErrorFromDict(unittest.TestCase):
    """error_from_dict 回放：按注册表还原、未知码回落基类。"""

    def test_restore_registered_class(self) -> None:
        err = error_from_dict({"code": "GateError", "message": "bad gate",
                               "details": {"t": 1}})
        self.assertIsInstance(err, GateError)
        self.assertEqual(err.message, "bad gate")
        self.assertEqual(err.details, {"t": 1})

    def test_restore_missing_column(self) -> None:
        # 按当前实现断言，已登记 TEST_ISSUES：MissingColumnError 构造签名为
        # (missing, details=...)，error_from_dict 按基类签名 (message=..., details=...)
        # 调用会抛 TypeError；本测试固化该限制行为。
        with self.assertRaises(TypeError):
            error_from_dict({"code": "MissingColumnError",
                             "message": "missing required columns: q"})

    def test_unknown_code_falls_back_to_base(self) -> None:
        err = error_from_dict({"code": "NoSuchError", "message": "m"})
        self.assertIsInstance(err, RagasError)
        self.assertNotIsInstance(err, ValidationError)

    def test_missing_code_falls_back(self) -> None:
        err = error_from_dict({"message": "hello"})
        self.assertIsInstance(err, RagasError)
        self.assertEqual(err.message, "hello")

    def test_missing_message_defaults_empty(self) -> None:
        err = error_from_dict({"code": "RagasError"})
        self.assertEqual(err.message, "")

    def test_missing_details_defaults_dict(self) -> None:
        err = error_from_dict({"code": "CacheKeyError", "message": "m"})
        self.assertEqual(err.details, {})

    def test_roundtrip_to_dict_then_from_dict(self) -> None:
        # 按当前实现断言，已登记 TEST_ISSUES：to_dict 产出 machine code（小写码），
        # 而 ERROR_REGISTRY 键是类名，回放时回落 RagasError；消息文本保留。
        original = JudgeScriptExhausted("exhausted")
        restored = error_from_dict(original.to_dict())
        self.assertIsInstance(restored, RagasError)
        self.assertNotIsInstance(restored, JudgeScriptExhausted)
        self.assertEqual(restored.message, "exhausted")


if __name__ == "__main__":
    unittest.main()
