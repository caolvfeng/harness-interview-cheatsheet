# -*- coding: utf-8 -*-
"""demo_21_report —— 第 21 章：结果分析与报告（Markdown 表格、按 persona 切片、失败聚类、JSONL 导出）。

展示什么
--------
1. ``evaluate`` 跑 4 条共享单轮样本（默认 4 指标），``to_markdown(result)`` 全文打印；
2. ``slice_scores`` 按 ``persona_name`` 切片求均值；
3. ``cluster_failures(result, "faithfulness", 0.5)`` 聚类失败样本（严格小于阈值）；
4. ``result.per_sample(3)`` 打印第 4 条逐指标得分；
5. 结果导出 JSONL 报告到 ``outputs/_work/demo_21``，打印行数。

对应讲义：第 21 章 §三 聚合表 / §四 切片分析 / §五 失败聚类 / §六 报告导出。
真实锚点：``src/ragas/experiment.py`` 与 CLI 表格输出；仓库本身不做失败聚类门禁（P3-10）。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import default_judge, display_path, fresh_dir, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import cluster_failures, evaluate, slice_scores, to_markdown  # noqa: E402


def main() -> None:
    print("demo_21_report — 结果分析与报告：Markdown、切片、失败聚类、JSONL 导出")

    print(section("1. 全量评测与 Markdown 报告"))
    dataset = make_dataset()
    result = evaluate(dataset, judge=default_judge(), embeddings=make_embeddings())
    result.run_id = "demo-run"
    print(to_markdown(result))

    print(section("2. 按 persona_name 切片聚合"))
    slices = slice_scores(result, lambda sample, index: sample.persona_name)
    for key, scores in sorted(slices.items()):
        print(kv(f"slice_{key}", {k: round(v, 6) for k, v in sorted(scores.items())}))

    print(section("3. 失败聚类：faithfulness < 0.5（0.5 本身不计失败）"))
    clusters = cluster_failures(result, "faithfulness", 0.5)
    for prefix, cases in sorted(clusters.items()):
        print(kv(f"cluster_{prefix}", cases))

    print(section("4. 第 4 条样本逐指标得分"))
    print(kv("per_sample_3", {k: round(v, 6) for k, v in sorted(result.per_sample(3).items())}))

    print(section("5. 导出 JSONL 报告"))
    report_dir = fresh_dir("demo_21")
    report_path = report_dir / "report.jsonl"
    rows = []
    for index, sample in enumerate(dataset.to_list()):
        rows.append({
            "index": index,
            "sample": sample,
            "scores": {k: round(v, 6) for k, v in result.per_sample(index).items()},
        })
    with open(report_path, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(kv("jsonl_path", display_path(report_path)))
    print(kv("jsonl_lines", len(rows)))

    print(section("结论"))
    print("- 切片聚合按调用方给定的键函数分组，组内逐指标求均值（NaN 过滤）。")
    print("- 失败判定为分数严格小于阈值；faithfulness=0.5 的样本不进失败聚类。")
    print("- JSONL 逐行序列化样本与得分，便于回灌回归集或接入外部报告系统。")


if __name__ == "__main__":
    main()
