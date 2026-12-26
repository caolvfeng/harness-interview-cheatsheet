# -*- coding: utf-8 -*-
"""demo_08_generation_flow —— 第 8 章：从语料图谱到可评测样本的生成全流程。

展示什么
--------
1. CORPUS → 建图 → 抽取变换 → ``generate_testset(testset_size=5)`` 合成测试集；
2. 测试集 ``to_list`` 落 JSONL 再 ``from_jsonl`` 读回，条数相等；
3. 给合成样本手工补 response / reference / retrieved_contexts 得到可评测样本，evaluate 两条；
4. num_personas=3 时 persona 按 index % 3 循环的规律。

对应讲义：第二篇 第 8 章「generate 总流程与默认查询分布」；第 9 章「测试集保存复用与质量控制」。
真实锚点：``src/ragas/testset/synthesizers/generate.py``（L414-L426）、
``testset_schema.py``（TestsetSample / to_evaluation_dataset L61-L78）；mini 镜像：
``mini_ragas/synthesizers.py``、``mini_ragas/schema.py``。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import (  # noqa: E402
    CORPUS,
    agg_line,
    default_judge,
    fresh_dir,
    kv,
    make_embeddings,
    make_graph,
    section,
)
from mini_ragas import (  # noqa: E402
    EvaluationDataset,
    KeyphrasesExtractor,
    NERExtractor,
    apply_transforms,
    evaluate,
    generate_testset,
)


def main() -> None:
    print("demo_08_generation_flow — 语料 → 图谱 → 变换 → 合成测试集 → 回填评测")

    print(section("8.1 建图与抽取变换"))
    kg = make_graph()
    apply_transforms(kg, [KeyphrasesExtractor(), NERExtractor()])
    print(kv("n_nodes", len(kg)))
    print(kv("n_relationships", len(kg.relationships())))

    print(section("8.2 合成 5 条测试集并落 JSONL 往返"))
    testset = generate_testset(kg, testset_size=5, num_personas=3)
    rows = testset.to_list()
    work = fresh_dir("demo_08")
    jsonl_path = work / "testset.jsonl"
    EvaluationDataset.from_list(rows).to_jsonl(str(jsonl_path))
    restored = EvaluationDataset.from_jsonl(str(jsonl_path))
    print(kv("file_name", jsonl_path.name))
    print(kv("n_generated", len(testset)))
    print(kv("round_trip_equal", len(restored) == len(rows)))
    for index, row in enumerate(rows[:4]):
        print(kv(f"sample_{index}", {
            "user_input": row["user_input"],
            "persona_name": row["persona_name"],
        }))
    print(kv("persona_cycle", [row["persona_name"] for row in rows]))

    print(section("8.3 回填 response / reference / retrieved_contexts 后评测两条"))
    # 合成样本只有查询与角色；回填检索上下文、回答与参考真值，得到可评测单轮样本。
    rows[0].update({
        "retrieved_contexts": [CORPUS[1]["text"]],
        "response": CORPUS[1]["text"][:20],
        "reference": CORPUS[1]["text"][:20],
    })
    rows[1].update({
        "retrieved_contexts": [CORPUS[0]["text"]],
        "response": CORPUS[0]["text"][:20],
        "reference": CORPUS[0]["text"][:20],
    })
    eval_dataset = EvaluationDataset.from_list(rows[:2])
    result = evaluate(eval_dataset, judge=default_judge(), embeddings=make_embeddings())
    print(kv("n_eval_samples", len(eval_dataset)))
    print(kv("backfilled_fields", ["retrieved_contexts", "response", "reference"]))
    print(kv("row0_response", rows[0]["response"]))
    print(agg_line(result))

    print(section("结论"))
    print("- 合成链路：文档 → KnowledgeGraph → 抽取变换 enrich → 合成器按场景产出 SingleTurnSample。")
    print("- 测试集经 JSONL 落盘复用；合成样本默认不带 response/reference，评测前需回填检索上下文与真值。")
    print("- num_personas=3 时 persona_name 按 persona-1 / persona-2 / persona-3 循环，第 4、5 条回到 persona-1 / persona-2。")


if __name__ == "__main__":
    main()
