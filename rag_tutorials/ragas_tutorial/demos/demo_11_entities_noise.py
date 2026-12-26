# -*- coding: utf-8 -*-
"""demo_11_entities_noise —— 第 11 章：Context Entity Recall 与 Noise Sensitivity。

展示什么：
1. ``ContextEntityRecall`` 在 4 条共享样本上的分数与 overlap / reference 实体集合；
2. 本地一条 retrieved 缺实体的样本，实体召回分数下降；
3. ``NoiseSensitivity`` 在 relevant / irrelevant 两种 mode 下，对「相关文档排第 1 / 排最后」
   两条本地样本给出不同分数；
4. 非法 mode 抛 ``ValidationError`` 并打印文案；
5. ``evaluate`` 在 4 条共享样本上同时跑两个指标并聚合。

对应讲义：第 11 章 §三、§四；真实锚点对照 ``src/ragas/metrics/_context_entities_recall.py``、
``src/ragas/metrics/_noise_sensitivity.py``。

口径边界：真实侧实体由 LLM 抽取（P2-9，LLM 依赖指标）；mini 用词面实体集合近似。
NoiseSensitivity 真实侧 mode 取值域仅 relevant/irrelevant（P2-5）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import DOC_TEXT, default_judge, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    ContextEntityRecall,
    NoiseSensitivity,
    SingleTurnSample,
    ValidationError,
    evaluate,
)

GOOD = DOC_TEXT["doc-b"]
NOISE = DOC_TEXT["doc-a"]

#: 相关文档排第 1。
TOP_SAMPLE = SingleTurnSample(
    user_input="冷链专线的温控与城市连接是怎样的？",
    retrieved_contexts=[GOOD, NOISE],
    reference_contexts=[GOOD],
)
#: 相关文档排最后。
LAST_SAMPLE = SingleTurnSample(
    user_input="冷链专线的温控与城市连接是怎样的？",
    retrieved_contexts=[NOISE, GOOD],
    reference_contexts=[GOOD],
)


def main() -> None:
    print("demo_11_entities_noise — Entity Recall / Noise Sensitivity 近似口径")

    print(section("1. ContextEntityRecall：4 条共享样本的实体集合比对"))
    entity_metric = ContextEntityRecall()
    dataset = make_dataset()
    for index, sample in enumerate(dataset.samples):
        result = entity_metric.score(sample)
        print(kv(f"sample_{index}", {"score": result.score, "metadata": result.metadata,
                                     "reason": result.reason}))

    print(section("2. 本地样本：retrieved 缺实体，召回分数下降"))
    missing_sample = SingleTurnSample(
        user_input="冷链专线由谁负责、使用什么设备？",
        retrieved_contexts=["冷藏车厢由华南冷链专线使用。"],
        reference="华南冷链专线与冷藏车厢由陈思远负责运营。",
    )
    missing_result = entity_metric.score(missing_sample)
    print(kv("score", missing_result.score))
    print(kv("metadata", missing_result.metadata))
    print(kv("reason", missing_result.reason))

    print(section("3. NoiseSensitivity：relevant / irrelevant 两种 mode × 排位对比"))
    for mode in ("relevant", "irrelevant"):
        top = NoiseSensitivity(mode=mode).score(TOP_SAMPLE)
        last = NoiseSensitivity(mode=mode).score(LAST_SAMPLE)
        print(kv(mode, {
            "good_rank_1": {"score": top.score, "metadata": top.metadata},
            "good_rank_last": {"score": last.score, "metadata": last.metadata},
        }))

    print(section("4. 非法 mode：构造即抛 ValidationError"))
    try:
        NoiseSensitivity(mode="strict")
    except ValidationError as exc:
        print(kv("error", str(exc)))
        print(kv("code", exc.code))

    print(section("5. evaluate：4 条共享样本聚合"))
    result = evaluate(
        dataset,
        metrics=["context_entity_recall", "noise_sensitivity"],
        judge=default_judge(),
        embeddings=make_embeddings(),
    )
    aggregate = {k: round(v, 6) for k, v in result.aggregate().items()}
    print(kv("aggregate", aggregate))
    print(kv("scores", result.scores))

    print(section("结论"))
    print("- Entity Recall = 交集实体数 / reference 实体数；retrieved 漏掉实体时分数按缺交比例下降。")
    print("- NoiseSensitivity relevant 看相关上下文的平均相对排位，irrelevant 看噪声落在上半区的比例。")
    print("- mode 取值域仅 relevant/irrelevant；其余取值在指标构造阶段直接抛 ValidationError。")


if __name__ == "__main__":
    main()
