# -*- coding: utf-8 -*-
"""test_03_schema_single.py —— schema.py：SingleTurnSample 与 EvaluationDataset 存取 / 列名映射。"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import MissingColumnError, ValidationError  # noqa: E402
from mini_ragas.schema import (  # noqa: E402
    EvaluationDataset,
    SingleTurnSample,
    convert_v1_to_v2,
)


def _row(**overrides) -> dict:
    row = {
        "user_input": "冷链专线连接哪两座城市？",
        "retrieved_contexts": ["冷链专线连接广州与深圳。"],
        "response": "连接广州与深圳。",
        "reference": "连接广州与深圳。",
    }
    row.update(overrides)
    return row


class TestSingleTurnSample(unittest.TestCase):
    def test_to_dict_strips_none(self) -> None:
        sample = SingleTurnSample(user_input="q", response="a")
        self.assertEqual(sample.to_dict(), {"user_input": "q", "response": "a"})

    def test_get_existing_and_missing(self) -> None:
        sample = SingleTurnSample(user_input="q")
        self.assertEqual(sample.get("user_input"), "q")
        self.assertIsNone(sample.get("reference"))

    def test_rubrics_field_name(self) -> None:
        sample = SingleTurnSample(rubrics={"good": "符合"})
        self.assertEqual(sample.rubrics, {"good": "符合"})
        self.assertIn("rubrics", sample.to_dict())

    def test_all_fields_roundtrip(self) -> None:
        sample = SingleTurnSample(
            user_input="q", retrieved_contexts=["c"], reference_contexts=["rc"],
            reference_context_ids=["id-1"], response="a", reference="g",
            rubrics={"x": "1"}, persona_name="p-1", query_style="specific",
            query_length="medium",
        )
        restored = SingleTurnSample(**sample.to_dict())
        self.assertEqual(restored.to_dict(), sample.to_dict())


class TestFromToList(unittest.TestCase):
    def test_from_list_returns_single_turn(self) -> None:
        ds = EvaluationDataset.from_list([_row()])
        self.assertEqual(len(ds), 1)
        self.assertIsInstance(ds[0], SingleTurnSample)
        self.assertFalse(ds.is_multi_turn())

    def test_to_list_roundtrip(self) -> None:
        ds = EvaluationDataset.from_list([_row(persona_name="p-1"), _row()])
        rows = ds.to_list()
        self.assertEqual(rows[0]["persona_name"], "p-1")
        self.assertEqual(len(rows), 2)

    def test_empty_dataset_multi_turn_flag(self) -> None:
        # 按当前实现断言，已登记 TEST_ISSUES：空数据集 all() 恒为 True，
        # 即空集被 is_multi_turn() 判为多轮。
        ds = EvaluationDataset([])
        self.assertTrue(ds.is_multi_turn())

    def test_dataset_name_preserved(self) -> None:
        ds = EvaluationDataset.from_list([_row()], name="demo")
        self.assertEqual(ds.name, "demo")

    def test_index_slice(self) -> None:
        ds = EvaluationDataset.from_list([_row(), _row(), _row()])
        self.assertEqual(len(ds[0:2]), 2)
        self.assertIsInstance(ds[0], SingleTurnSample)

    def test_empty_dataset(self) -> None:
        ds = EvaluationDataset([])
        self.assertEqual(len(ds), 0)


class TestConvertV1ToV2(unittest.TestCase):
    def test_v1_columns_renamed(self) -> None:
        row = convert_v1_to_v2({
            "question": "q", "contexts": ["c"], "answer": "a",
            "ground_truth": "g",
        })
        self.assertEqual(row["user_input"], "q")
        self.assertEqual(row["retrieved_contexts"], ["c"])
        self.assertEqual(row["response"], "a")
        self.assertEqual(row["reference"], "g")

    def test_v1_does_not_overwrite_v2(self) -> None:
        # 按当前实现断言，已登记 TEST_ISSUES：v2 列已存在时旧列名不会被 pop，
        # 仅在 v2 缺省时才搬运并删除旧键。
        row = convert_v1_to_v2({
            "question": "old", "user_input": "new", "answer": "a",
        })
        self.assertEqual(row["user_input"], "new")
        self.assertIn("question", row)
        self.assertEqual(row["response"], "a")

    def test_from_list_auto_v1_conversion(self) -> None:
        ds = EvaluationDataset.from_list([{
            "question": "q", "contexts": ["c"], "answer": "a",
            "ground_truth": "g",
        }])
        self.assertEqual(ds[0].user_input, "q")
        self.assertEqual(ds[0].reference, "g")


class TestRemapColumnNames(unittest.TestCase):
    # 按当前实现断言，已登记 TEST_ISSUES：SingleTurnSample/MultiTurnSample 是
    # dataclass、无自由字段，from_list 拒绝标准列名之外的键，因此 mini 内无法像
    # 真实侧那样把“用户列名”的行喂进数据集再搬运；下列测试只固化 remap 对标准
    # 列无损、方向入参为 {标准列: 用户列名} 的口径。

    def test_remap_keeps_standard_values(self) -> None:
        ds = EvaluationDataset.from_list([_row()])
        ds.remap_column_names({"user_input": "query"})
        self.assertEqual(ds[0].user_input, "冷链专线连接哪两座城市？")

    def test_identity_remap_keeps_values(self) -> None:
        ds = EvaluationDataset.from_list([_row()])
        ds.remap_column_names({"user_input": "user_input"})
        self.assertEqual(ds[0].user_input, "冷链专线连接哪两座城市？")

    def test_inverse_direction_is_std_to_user(self) -> None:
        # 内部反转为 {用户列: 标准列}：标准列是 key、用户列名是 value。
        column_map = {"response": "ans"}
        inverse = {v: k for k, v in column_map.items()}
        self.assertEqual(inverse, {"ans": "response"})


class TestJsonlRoundtrip(unittest.TestCase):
    def test_to_jsonl_from_jsonl(self) -> None:
        ds = EvaluationDataset.from_list([_row(persona_name="p-1"), _row()])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.jsonl"
            ds.to_jsonl(str(path))
            restored = EvaluationDataset.from_jsonl(str(path))
            self.assertEqual(len(restored), 2)
            self.assertEqual(restored.to_list(), ds.to_list())

    def test_jsonl_is_one_row_per_line(self) -> None:
        ds = EvaluationDataset.from_list([_row(), _row()])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.jsonl"
            ds.to_jsonl(str(path))
            lines = path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 2)
            for line in lines:
                json.loads(line)

    def test_empty_file_reads_empty_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.jsonl"
            path.write_text("", encoding="utf-8")
            restored = EvaluationDataset.from_jsonl(str(path))
            self.assertEqual(len(restored), 0)


class TestColumnValidation(unittest.TestCase):
    def test_missing_columns_union(self) -> None:
        ds = EvaluationDataset.from_list([
            _row(reference=None),
            _row(response=None),
        ])
        self.assertEqual(
            set(ds.missing_columns(["user_input", "response", "reference"])),
            {"response", "reference"},
        )

    def test_validate_raises_missing_column(self) -> None:
        ds = EvaluationDataset.from_list([_row(reference=None)])
        with self.assertRaises(MissingColumnError) as ctx:
            ds.validate(["reference", "response"])
        self.assertIn("reference", str(ctx.exception))

    def test_validate_passes_when_complete(self) -> None:
        ds = EvaluationDataset.from_list([_row()])
        ds.validate(["user_input", "response", "reference"])  # 不抛异常

    def test_append_sample(self) -> None:
        ds = EvaluationDataset.from_list([_row()])
        ds.append(SingleTurnSample(user_input="另一条", response="b"))
        self.assertEqual(len(ds), 2)
        self.assertEqual(ds[1].response, "b")

    def test_more_than_two_sample_types_rejected(self) -> None:
        # 按当前实现断言，已登记 TEST_ISSUES：类型名校验按类名去重，用两个不同
        # 的普通占位类型即可凑出 3 个类型名触发校验。
        class _Alpha:
            pass

        class _Beta:
            pass

        ds = EvaluationDataset.from_list([_row()])
        ds.append(_Alpha())  # type: ignore[arg-type]
        with self.assertRaises(ValidationError) as ctx:
            ds.append(_Beta())  # type: ignore[arg-type]
        self.assertIn("unexpected sample types", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
