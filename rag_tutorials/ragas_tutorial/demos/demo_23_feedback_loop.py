# -*- coding: utf-8 -*-
"""demo_23_feedback_loop —— 第 23 章：生产反馈闭环（bad case 挖掘 → 回写数据集 → 回归评测）。

展示什么
--------
1. ``bad_cases`` 挖掘 faithfulness 低于 0.5 的样本下标与分数；
2. ``bad_cases_to_samples`` 还原为深拷贝新样本，打印新样本数与首条 user_input；
3. ``append_to_dataset`` 追加后数据集长度 4 → 5；
4. 追加后的数据集再 ``evaluate(metrics=["faithfulness"])``，对比新旧 aggregate；
5. 闭环四步说明；数据集 ``to_jsonl`` 落盘到 ``outputs/_work/demo_23`` 并打印行数。

教学补充声明：真实 ragas v0.4.4 只提供数据集存取与必选列契约，不内置 bad case 挖掘与
回写流程（P3-10）；``feedback.py`` 是本教程第 23 章反馈闭环的 mini 镜像。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import default_judge, display_path, fresh_dir, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    append_to_dataset,
    bad_cases,
    bad_cases_to_samples,
    evaluate,
)


def main() -> None:
    print("demo_23_feedback_loop — 生产反馈闭环：bad case → 数据集 → 回归评测")

    print(section("1. 首轮评测与 bad case 挖掘"))
    dataset = make_dataset()
    result = evaluate(dataset, judge=default_judge(), embeddings=make_embeddings(),
                      metrics=["faithfulness"])
    old_aggregate = {k: round(v, 6) for k, v in sorted(result.aggregate().items())}
    cases = bad_cases(result, "faithfulness", 0.5)
    print(kv("old_aggregate", old_aggregate))
    print(kv("bad_cases", cases))

    print(section("2. bad case 还原为新样本"))
    samples = bad_cases_to_samples(result, dataset, "faithfulness", 0.5)
    print(kv("new_sample_count", len(samples)))
    print(kv("first_user_input", samples[0].user_input if samples else None))

    print(section("3. 回写数据集并回归评测"))
    before = len(dataset)
    appended = append_to_dataset(dataset, samples)
    after = len(dataset)
    print(kv("len_before", before))
    print(kv("appended", appended))
    print(kv("len_after", after))

    regression = evaluate(dataset, metrics=["faithfulness"])
    new_aggregate = {k: round(v, 6) for k, v in sorted(regression.aggregate().items())}
    print(kv("new_aggregate", new_aggregate))
    print(kv("aggregate_delta", {
        k: round(new_aggregate[k] - old_aggregate[k], 6) for k in old_aggregate
    }))

    print(section("4. 闭环流程说明"))
    print("- 步骤一：在生产 / 评测集上跑指标，按阈值挖 bad case（分数严格低于阈值）。")
    print("- 步骤二：把 bad case 深拷贝为新样本，字段不与原样本共享可变对象。")
    print("- 步骤三：追加进回归数据集，随版本迭代持续保留这些失败样本。")
    print("- 步骤四：下一轮评测回归同一批样本，确认问题修复且未引入新回归。")

    print(section("5. 回归数据集 JSONL 落盘"))
    report_dir = fresh_dir("demo_23")
    jsonl_path = report_dir / "regression.jsonl"
    dataset.to_jsonl(str(jsonl_path))
    line_count = sum(1 for _ in open(jsonl_path, "r", encoding="utf-8"))
    print(kv("jsonl_path", display_path(jsonl_path)))
    print(kv("jsonl_lines", line_count))

    print(section("结论"))
    print("- bad case 回写是深拷贝；追加进数据集后可直接进入下一轮 evaluate。")
    print("- 回归集只增不减：历史失败样本被固化，防止同类问题在后续版本复发。")
    print("- 真实 ragas 不内置该闭环；本模块为 mini 教学补充，生产侧可对接内部样本库。")


if __name__ == "__main__":
    main()
