# -*- coding: utf-8 -*-
"""demo_02_load_align —— 第 2 章：数据集加载、v1→v2 列名转换与缺失列对齐。

展示什么
--------
1. v1 旧列名（question/contexts/answer/ground_truth）经 ``from_list`` 自动转 v2 标准列；
2. ``remap_column_names`` 的映射方向 ``{标准列: 用户列名}`` 与内部反转口径；
3. ``missing_columns`` / ``validate`` 缺列抛 ``MissingColumnError``；JSONL 往返与空文件数据集。

对应讲义：第 2 章「EvaluationDataset 与加载 / 序列化函数」；第 3 章「字段映射、
缺失值对齐与 v1→v2 列名转换」。
真实锚点：``src/ragas/dataset_schema.py``（L272-L299）、``src/ragas/validation.py``
（L14-L20）、``src/ragas/utils.py``（L213-L239）；mini 镜像：``mini_ragas/schema.py``。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import fresh_dir, kv, section  # noqa: E402
from mini_ragas import EvaluationDataset, MissingColumnError, convert_v1_to_v2  # noqa: E402


def main() -> None:
    print("demo_02_load_align — v1 列名转换、列名映射方向与缺失列校验")

    print(section("2.1 v1 旧列名自动转换为 v2 标准列"))
    v1_rows = [
        {
            "question": "自动分拣线每天能处理多少件包裹？",
            "contexts": ["自动分拣线每天可处理十二万件包裹。"],
            "answer": "自动分拣线每天可处理十二万件包裹。",
            "ground_truth": "自动分拣线每天可处理十二万件包裹。",
            "persona_name": "persona-1",
        }
    ]
    converted = convert_v1_to_v2(v1_rows[0])
    print(kv("v1_row", v1_rows[0]))
    print(kv("v2_row", converted))
    dataset = EvaluationDataset.from_list(v1_rows)
    print(kv("dataset_keys", sorted(dataset.to_list()[0].keys())))

    print(section("2.2 remap_column_names 映射方向：{标准列: 用户列名}"))
    column_map = {"user_input": "问题", "response": "答案", "reference": "真值"}
    inverse = {user_col: std_col for std_col, user_col in column_map.items()}
    print(kv("column_map", column_map))
    print(kv("inverse_map", inverse))
    # 外部表中文列名先按映射对齐成标准字典；mini 样本构造只接受标准列名。
    source_rows = [{"问题": "冷藏车厢的温控范围是多少？", "答案": "二到八摄氏度。", "真值": "温控范围为二到八摄氏度。"}]
    aligned = [
        {std_col: row[user_col] for std_col, user_col in column_map.items() if user_col in row}
        for row in source_rows
    ]
    aligned_dataset = EvaluationDataset.from_list(aligned)
    aligned_dataset.remap_column_names(column_map)
    print(kv("user_input_after", aligned_dataset[0].user_input))
    print(kv("response_after", aligned_dataset[0].response))

    print(section("2.3 缺失列校验：缺 reference 抛 MissingColumnError"))
    partial = EvaluationDataset.from_list([{"user_input": "智能调度系统由哪个部门运维？", "response": "信息部运维。"}])
    print(kv("missing_columns", partial.missing_columns(["reference"])))
    try:
        partial.validate(["reference"])
    except MissingColumnError as exc:
        print(kv("validate_error", str(exc)))

    print(section("2.4 JSONL 往返与空 JSONL 数据集"))
    work = fresh_dir("demo_02")
    jsonl_path = work / "aligned.jsonl"
    dataset.to_jsonl(str(jsonl_path))
    restored = EvaluationDataset.from_jsonl(str(jsonl_path))
    print(kv("file_name", jsonl_path.name))
    print(kv("round_trip_equal", restored.to_list() == dataset.to_list()))
    empty_path = work / "empty.jsonl"
    empty_path.write_text("", encoding="utf-8")
    empty_dataset = EvaluationDataset.from_jsonl(str(empty_path))
    print(kv("empty_file_name", empty_path.name))
    print(kv("empty_len", len(empty_dataset)))

    print(section("结论"))
    print("- v1 旧列名 question/contexts/answer/ground_truth 由 convert_v1_to_v2 自动转 v2，不需要手工对齐。")
    print("- remap_column_names 方向为 {标准列: 用户列名}，内部反转为 {用户列: 标准列} 后搬运值。")
    print("- 数据集只提供 JSONL 存取（to_jsonl/from_jsonl），空文件读回为空数据集，len==0。")


if __name__ == "__main__":
    main()
