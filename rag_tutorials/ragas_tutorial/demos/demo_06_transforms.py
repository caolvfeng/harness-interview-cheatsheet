# -*- coding: utf-8 -*-
"""demo_06_transforms —— 第 6 章：图谱变换流水线（切分 / 抽取 / 相似度构建）。

展示什么
--------
1. 依次应用 HeadlineSplitter / HeadlinesExtractor / SummaryExtractor / TitleExtractor /
   KeyphrasesExtractor / NERExtractor / ThemesExtractor，查看文档节点属性键与取值；
2. JaccardSimilarityBuilder 回填关系 similarity，OverlapScoreBuilder 回填 properties["overlap"]；
3. ``Parallel`` 组合两个变换在独立图谱上执行。

对应讲义：第二篇 第 6 章「Transforms：转换基类、引擎与默认流水线」。
真实锚点：``src/ragas/testset/transforms/extractors/llm_based.py``
（summary L172 / keyphrases L197 / title L228 / headlines L253 / entities L285 / themes L392）、
``relationship_builders/traditional.py``（Jaccard / Overlap）；mini 镜像：``mini_ragas/transforms.py``。
口径说明：mini 抽取全部规则化（句读切分 / 词面集合），不调 LLM；属性键为 summary/keyphrases/
title/headlines/entities/themes，不是 keywords/topics/abstract。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import kv, make_graph, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    HeadlineSplitter,
    HeadlinesExtractor,
    JaccardSimilarityBuilder,
    KeyphrasesExtractor,
    NERExtractor,
    OverlapScoreBuilder,
    Parallel,
    SummaryExtractor,
    ThemesExtractor,
    TitleExtractor,
    apply_transforms,
    round6,
)


def main() -> None:
    print("demo_06_transforms — 图谱抽取变换、关系相似度与 Parallel 组合")

    print(section("6.1 抽取流水线：文档节点属性 enrich"))
    kg = make_graph()
    apply_transforms(kg, [
        HeadlineSplitter(),
        HeadlinesExtractor(),
        SummaryExtractor(),
        TitleExtractor(),
        KeyphrasesExtractor(),
        NERExtractor(),
        ThemesExtractor(),
    ])
    doc = kg.get_node("doc-b")
    print(kv("property_keys", sorted(doc.properties.keys())))
    print(kv("headlines", doc.properties["headlines"]))
    print(kv("summary", doc.properties["summary"]))
    print(kv("title", doc.properties["title"]))
    print(kv("keyphrases", doc.properties["keyphrases"]))
    print(kv("entities", doc.properties["entities"]))
    print(kv("themes", doc.properties["themes"]))

    print(section("6.2 关系相似度构建：Jaccard 与 Overlap 回填"))
    apply_transforms(kg, [JaccardSimilarityBuilder(), OverlapScoreBuilder()])
    for index, rel in enumerate(kg.relationships()[:3]):
        print(kv(f"rel_{index}", {
            "source": rel.source,
            "target": rel.target,
            "similarity": round6(rel.similarity),
            "overlap": rel.properties.get("overlap"),
        }))

    print(section("6.3 Parallel 组合：两个变换打包为一个节点（mini 内串行执行）"))
    parallel_kg = make_graph()
    apply_transforms(parallel_kg, [Parallel([SummaryExtractor(), KeyphrasesExtractor()])])
    doc_a = parallel_kg.get_node("doc-a")
    print(kv("parallel_keys", sorted(doc_a.properties.keys())))
    print(kv("parallel_summary", doc_a.properties["summary"]))
    print(kv("parallel_keyphrases_head", doc_a.properties["keyphrases"][:8]))

    print(section("结论"))
    print("- 抽取器默认属性键：headlines / summary / title / keyphrases / entities / themes。")
    print("- JaccardSimilarityBuilder 按节点 token 集合回填关系 similarity；OverlapScoreBuilder 写 properties[overlap]。")
    print("- Parallel 把多个变换打包为一个 Transform；mini 内按确定性顺序串行执行，结果与顺序无关时等价。")


if __name__ == "__main__":
    main()
