# -*- coding: utf-8 -*-
"""demo_22_ci_gate —— 第 22 章：CI 回归门禁（基线对比、阈值判定、未知指标报错、默认阈值表）。

展示什么
--------
1. 构造基线 ``Baseline("main", ...)`` 与当前评测结果，``compare_runs`` 打印逐指标 delta；
2. ``check_gate(comparison, {"faithfulness": -0.05})`` → ``passed=False``，打印 failures；
3. 放宽阈值 ``-0.1`` → ``passed=True``；
4. 未知指标阈值触发 ``GateError`` 文案；
5. 打印 ``DEFAULT_THRESHOLDS`` 默认阈值表。

教学补充声明：真实 ragas v0.4.4 **没有内置阈值门禁**——``validation.py`` 只做列存在性与
类型校验，CLI ``evals --baseline`` 仅展示 baseline / delta；``gate.py`` 是本教程在外部 CI
层自建门禁的 mini 镜像（P3-10）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import default_judge, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    DEFAULT_THRESHOLDS,
    Baseline,
    GateError,
    check_gate,
    compare_runs,
    evaluate,
)


def main() -> None:
    print("demo_22_ci_gate — CI 回归门禁：基线对比、阈值判定（mini 教学补充）")

    print(section("1. 基线与当前评测对比"))
    dataset = make_dataset()
    current = evaluate(dataset, judge=default_judge(), embeddings=make_embeddings())
    baseline = Baseline(
        "main",
        {
            "faithfulness": 0.7,
            "answer_relevancy": 0.9,
            "context_precision": 1.0,
            "context_recall": 1.0,
        },
    )
    comparison = compare_runs(baseline, current)
    print(kv("baseline", comparison.baseline))
    print(kv("current", {k: round(v, 6) for k, v in sorted(comparison.current.items())}))
    print(kv("deltas", {k: ("nan" if v != v else round(v, 6)) for k, v in sorted(comparison.deltas.items())}))

    print(section("2. 阈值门禁：faithfulness 允许回落 0.05"))
    gate_strict = check_gate(comparison, {"faithfulness": -0.05})
    print(kv("passed_strict", gate_strict.passed))
    print(kv("failures_strict", gate_strict.failures))

    print(section("3. 放宽阈值：允许回落 0.1"))
    gate_relaxed = check_gate(comparison, {"faithfulness": -0.1})
    print(kv("passed_relaxed", gate_relaxed.passed))
    print(kv("failures_relaxed", gate_relaxed.failures))

    print(section("4. 未知指标阈值报错"))
    try:
        check_gate(comparison, {"faithfulness": -0.05, "nope": 0.0})
    except GateError as exc:
        print(kv("unknown_metric_error", f"{type(exc).__name__}: {exc}"))

    print(section("5. 默认阈值表"))
    print(kv("default_thresholds", dict(DEFAULT_THRESHOLDS)))

    print(section("结论"))
    print("- delta = 当前均值 - 基线均值；低于允许阈值即判失败，任一失败项存在则 passed=False。")
    print("- 阈值表中的指标必须在对比结果里存在，否则抛 GateError。")
    print("- 真实 ragas v0.4.4 无内置阈值门禁；本模块为 mini 教学补充，生产门禁需在外部 CI 层自建。")


if __name__ == "__main__":
    main()
