# -*- coding: utf-8 -*-
"""demo_16_answer_correctness —— 第 16 章：Answer Correctness 事实与语义对真值。

展示什么：
1. ``AnswerCorrectness()`` 对 4 条共享样本的分数与 tp/fp/fn、factuality、semantic、weights；
2. ``weights=(1.0, 0.0)`` 时只看事实性，且 weights[1]==0 不建 embedding（``embeddings is None``）；
3. ``weights=(0.5, 0.5)`` 对比默认 ``(0.75, 0.25)`` 的数值差；
4. ``weights=(0.75,)`` 长度非法，抛 ValidationError 文案；
5. ``evaluate`` 批量跑 answer_correctness 的聚合。

对应讲义：第 16 章 §三、§四；真实锚点对照 ``src/ragas/metrics/_answer_correctness.py``。

口径边界：weights 顺序为 (factuality, semantic_similarity)，不可对调（P2-3）；weights[1]==0
时跳过相似度分支（P2-12）。mini 的 factuality 为 tp/fp/fn 的 F1，semantic 为 HashEmbedding
余弦；真实侧分别由 LLM 事实判定与 embedding 模型给出。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import kv, make_dataset, section  # noqa: E402
from mini_ragas import AnswerCorrectness, ValidationError, evaluate  # noqa: E402


def _row_dump(metric: AnswerCorrectness, samples) -> list[dict]:
    out: list[dict] = []
    for sample in samples:
        result = metric.score(sample)
        out.append({"score": result.score, **result.metadata})
    return out


def main() -> None:
    print("demo_16_answer_correctness — 事实性 F1 与语义相似的加权")

    print(section("1. 默认 weights=(0.75, 0.25)：4 条共享样本"))
    dataset = make_dataset()
    default_metric = AnswerCorrectness()
    default_rows = _row_dump(default_metric, dataset.samples)
    for index, row in enumerate(default_rows):
        print(kv(f"sample_{index}", row))

    print(section("2. weights=(1.0, 0.0)：只用事实性，不建 embedding"))
    factuality_only = AnswerCorrectness(weights=(1.0, 0.0))
    print(kv("embeddings_is_none", factuality_only.embeddings is None))
    for index, row in enumerate(_row_dump(factuality_only, dataset.samples)):
        print(kv(f"sample_{index}", {"score": row["score"], "factuality": row["factuality"],
                                     "tp": row["tp"], "fp": row["fp"], "fn": row["fn"]}))

    print(section("3. weights=(0.5, 0.5) 对比默认 (0.75, 0.25)"))
    balanced = AnswerCorrectness(weights=(0.5, 0.5))
    balanced_rows = _row_dump(balanced, dataset.samples)
    for index, (def_row, bal_row) in enumerate(zip(default_rows, balanced_rows)):
        print(kv(f"sample_{index}", {
            "default": def_row["score"],
            "balanced": bal_row["score"],
            "gap": round(def_row["score"] - bal_row["score"], 6),
        }))

    print(section("4. weights 长度非法：构造即抛 ValidationError"))
    try:
        AnswerCorrectness(weights=(0.75,))
    except ValidationError as exc:
        print(kv("error", str(exc)))
        print(kv("code", exc.code))

    print(section("5. evaluate：批量聚合"))
    result = evaluate(dataset, metrics=["answer_correctness"])
    aggregate = {k: round(v, 6) for k, v in result.aggregate().items()}
    print(kv("aggregate", aggregate))
    print(kv("scores", result.scores))

    print(section("结论"))
    print("- Answer Correctness = 事实性 F1 与语义相似度按 weights 加权；tp/fp/fn 来自 reference 与 response 的 claim 比对。")
    print("- 语义权重为 0 时不构造 embedding 模型；调整 weights 等价于在「对真值」与「像真值」之间改偏向。")
    print("- weights 必须是长度 2 的元组，顺序为事实性在前、语义在后。")


if __name__ == "__main__":
    main()
