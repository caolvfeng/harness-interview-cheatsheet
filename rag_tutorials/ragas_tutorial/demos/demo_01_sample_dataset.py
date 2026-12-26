# -*- coding: utf-8 -*-
"""demo_01_sample_dataset —— 第 1 章：SingleTurnSample / MultiTurnSample 字段与数据集装配。

展示什么
--------
1. 单轮样本字段口径与 ``EvaluationDataset.from_list`` 装配、``to_list`` 序列化；
2. 多轮样本的 ``response`` / ``tool_calls`` 派生属性，ToolMessage 打头的次序校验；
3. ``to_jsonl`` / ``from_jsonl`` 往返一致性，以及样本字段名 ``rubrics``（不是 ``rubric``）。

对应讲义：第 1 章「样本数据模型：SingleTurnSample / MultiTurnSample」。
真实锚点：``src/ragas/dataset_schema.py``（SingleTurnSample L54-L97、
MultiTurnSample L100-L122、validate_user_input L124-L167）；
mini 镜像：``mini_ragas/schema.py``。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import fresh_dir, kv, make_dataset, multi_turn_sample, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    EvaluationDataset,
    SingleTurnSample,
    ToolMessage,
    ValidationError,
)


def main() -> None:
    print("demo_01_sample_dataset — 单轮 / 多轮样本字段与数据集 JSONL 往返")

    print(section("1.1 单轮样本字段：构造一条 SingleTurnSample"))
    sample = SingleTurnSample(
        user_input="星舟物流的华南冷链专线连接哪两座城市？",
        retrieved_contexts=["华南冷链专线连接广州与深圳。"],
        response="华南冷链专线连接广州与深圳。",
        reference="华南冷链专线连接广州与深圳。",
        rubrics={"accuracy": "回答与检索上下文一致"},
        persona_name="persona-1",
        query_style="specific",
        query_length="medium",
    )
    row = sample.to_dict()
    print(kv("field_keys", sorted(row.keys())))
    print(kv("sample", row))
    print(kv("rubrics_field", "rubrics"))
    print(kv("rubric_attr_exists", hasattr(sample, "rubric")))

    print(section("1.2 数据集装配：4 条单轮样本"))
    dataset = make_dataset()
    print(kv("n_samples", len(dataset)))
    print(kv("is_multi_turn", dataset.is_multi_turn()))
    first = dataset.to_list()[0]
    print(kv("first_row_keys", sorted(first.keys())))
    print(kv("first_row", first))

    print(section("1.3 多轮样本：response / tool_calls 派生属性"))
    multi = multi_turn_sample()
    print(kv("response", multi.response))
    print(kv("tool_calls", multi.tool_calls))
    print(kv("reference_topics", multi.reference_topics))
    print(kv("multi_turn_fields", sorted(multi.to_dict().keys())))

    print(section("1.4 消息次序校验：ToolMessage 打头触发 ValidationError"))
    try:
        EvaluationDataset.from_list([{
            "user_input": [{"role": "tool", "content": "运单在途", "tool_call_id": "c1"}],
        }])
    except ValidationError as exc:
        print(kv("validation_error", str(exc)))

    print(section("1.5 JSONL 往返：写入 fresh_dir 再读回，逐行相等"))
    work = fresh_dir("demo_01")
    jsonl_path = work / "dataset.jsonl"
    dataset.to_jsonl(str(jsonl_path))
    restored = EvaluationDataset.from_jsonl(str(jsonl_path))
    round_trip_equal = restored.to_list() == dataset.to_list()
    print(kv("file_name", jsonl_path.name))
    print(kv("n_restored", len(restored)))
    print(kv("round_trip_equal", round_trip_equal))

    print(section("结论"))
    print("- 单轮样本字段：user_input / retrieved_contexts / reference_contexts / response / reference / rubrics / persona_name / query_style / query_length。")
    print("- 多轮样本 user_input 是消息对象列表；ToolMessage 只能跟在带 tool_calls 的 AIMessage 或另一个 ToolMessage 后。")
    print("- 样本字段名是 rubrics；基类合法列名 VALID_COLUMNS 写作 rubric，两者口径不要混。")


if __name__ == "__main__":
    main()
