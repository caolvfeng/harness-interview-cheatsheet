# -*- coding: utf-8 -*-
"""demo_15_answer_relevancy —— 第 15 章：Answer Relevancy 反向生成问题与相似度。

展示什么：
1. ``AnswerRelevancy(strictness=3, judge=..., embeddings=...)`` 对 4 条共享样本的分数、
   metadata 反向问题与相似度；
2. strictness=1 vs strictness=3 的分数差异；
3. noncommittal（含糊）回答：反向问题全部命中 noncommittal 词表时 score=0.0；
4. strictness=0 抛 ValidationError 文案；
5. ``evaluate`` 批量跑 answer_relevancy 的聚合（0.910667）。

对应讲义：第 15 章 §三、§四；真实锚点对照 ``src/ragas/metrics/_answer_relevance.py``。

口径边界：真实侧由 LLM 反向生成问题、embedding 模型算余弦；mini 反向问题由 ScriptedJudge
提供，余弦走 HashEmbedding 确定性哈希向量。strictness 默认 3（P2-2）；全部问题含糊时分数
乘 0，而不是记 NaN（P2-14）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import default_judge, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    AnswerRelevancy,
    ScriptedJudge,
    SingleTurnSample,
    ValidationError,
    evaluate,
)

#: noncommittal 本地样本：回答含糊，judge 返回的反向问题同样命中含糊词表。
NONCOMMITTAL_SAMPLE = SingleTurnSample(
    user_input="冷链专线连接哪两座城市？",
    response="我不知道。",
)


def _noncommittal_judge() -> ScriptedJudge:
    return ScriptedJudge({
        ("answer_relevancy", str(i)): ["我不知道这个问题的答案"] for i in range(3)
    })


def main() -> None:
    print("demo_15_answer_relevancy — 反向问题与原问题的余弦相关性")

    print(section("1. strictness=3：4 条共享样本的问题 / 相似度 / 分数"))
    dataset = make_dataset()
    embeddings = make_embeddings()
    metric = AnswerRelevancy(strictness=3, judge=default_judge(), embeddings=embeddings)
    for index, sample in enumerate(dataset.samples):
        result = metric.score(sample)
        print(kv(f"sample_{index}", {
            "score": result.score,
            "questions": result.metadata["questions"],
            "similarities": result.metadata["similarities"],
            "all_noncommittal": result.metadata["all_noncommittal"],
        }))

    print(section("2. strictness=1 vs strictness=3 分数对照"))
    metric_s1 = AnswerRelevancy(strictness=1, judge=default_judge(), embeddings=embeddings)
    metric_s3 = AnswerRelevancy(strictness=3, judge=default_judge(), embeddings=embeddings)
    scores_s1 = [metric_s1.score(sample).score for sample in dataset.samples]
    scores_s3 = [metric_s3.score(sample).score for sample in dataset.samples]
    print(kv("strictness_1", scores_s1))
    print(kv("strictness_3", scores_s3))

    print(section("3. noncommittal 回答：全部反向问题含糊 → score=0.0"))
    nc_result = AnswerRelevancy(strictness=3, judge=_noncommittal_judge(), embeddings=embeddings).score(
        NONCOMMITTAL_SAMPLE)
    print(kv("score", nc_result.score))
    print(kv("all_noncommittal", nc_result.metadata["all_noncommittal"]))
    print(kv("questions", nc_result.metadata["questions"]))
    assert nc_result.score == 0.0, "noncommittal 样本分数应为 0.0"
    assert nc_result.metadata["all_noncommittal"] is True

    print(section("4. strictness=0：构造即抛 ValidationError"))
    try:
        AnswerRelevancy(strictness=0)
    except ValidationError as exc:
        print(kv("error", str(exc)))
        print(kv("code", exc.code))

    print(section("5. evaluate：批量聚合"))
    result = evaluate(
        dataset,
        metrics=["answer_relevancy"],
        judge=default_judge(),
        embeddings=embeddings,
    )
    aggregate = {k: round(v, 6) for k, v in result.aggregate().items()}
    print(kv("aggregate", aggregate))

    print(section("结论"))
    print("- Answer Relevancy = 反向生成问题与原问题余弦相似度的均值，strictness 决定反向问题条数。")
    print("- 反向问题全部含糊（noncommittal）时分数乘 0；含糊程度需在评测记录里可追溯。")
    print("- strictness 必须为正整数；默认值 3，不是 5。")


if __name__ == "__main__":
    main()
