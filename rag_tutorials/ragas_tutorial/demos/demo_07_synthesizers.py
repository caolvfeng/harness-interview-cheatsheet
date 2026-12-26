# -*- coding: utf-8 -*-
"""demo_07_synthesizers —— 第 7 章：单跳 / 多跳合成器与测试集生成入口。

展示什么
--------
1. 三个具体合成器各自 ``synthesize(kg)`` 的候选条数、前 2 条 user_input / style 与显式 name；
2. ``generate_testset(kg, testset_size=6, distributions=..., num_personas=3)`` 产出样本字段；
3. 异常路径：testset_size 非正、未知场景、缺 testset_size 参数。

对应讲义：第二篇 第 7 章「Synthesizer 基类与单跳 / 多跳合成器」；第 8 章「generate 总流程」。
真实锚点：``src/ragas/testset/synthesizers/single_hop/specific.py``（L41-L42）、
``multi_hop/specific.py``（L30-L33）、``multi_hop/abstract.py``（L32-L35）、
``generate.py``（L416-L425）；mini 镜像：``mini_ragas/synthesizers.py``。
口径说明：mini 查询由图谱节点标题 / 属性规则拼接，不调 LLM；候选按场景顺序拼接后循环取前 N 条。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import kv, make_graph, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    KeyphrasesExtractor,
    MultiHopAbstractQuerySynthesizer,
    MultiHopSpecificQuerySynthesizer,
    NERExtractor,
    SynthesizerError,
    SingleHopSpecificQuerySynthesizer,
    ValidationError,
    apply_transforms,
    generate_testset,
)


def main() -> None:
    print("demo_07_synthesizers — 三类查询合成器与 generate_testset 异常口径")

    print(section("7.1 三个合成器：候选条数、前 2 条样例与显式 name"))
    kg = make_graph()
    apply_transforms(kg, [KeyphrasesExtractor(), NERExtractor()])
    synthesizers = [
        SingleHopSpecificQuerySynthesizer(),
        MultiHopAbstractQuerySynthesizer(),
        MultiHopSpecificQuerySynthesizer(),
    ]
    for synthesizer in synthesizers:
        candidates = synthesizer.synthesize(kg)
        print(kv(synthesizer.name, {
            "candidate_count": len(candidates),
            "first_two": [
                {"user_input": c["user_input"], "style": c["style"]} for c in candidates[:2]
            ],
        }))

    print(section("7.2 generate_testset：6 条样本的查询 / 角色 / 风格 / 长度"))
    testset = generate_testset(
        kg,
        testset_size=6,
        distributions={
            "single_hop_specific": 0.5,
            "multi_hop_abstract": 0.25,
            "multi_hop_specific": 0.25,
        },
        num_personas=3,
    )
    print(kv("testset_size", len(testset)))
    for index, row in enumerate(testset.to_list()):
        print(kv(f"sample_{index}", {
            "user_input": row["user_input"],
            "persona_name": row["persona_name"],
            "query_style": row["query_style"],
            "query_length": row["query_length"],
        }))

    print(section("7.3 异常路径：非正规模板 / 未知场景 / 缺必填参数"))
    try:
        generate_testset(kg, testset_size=0)
    except ValidationError as exc:
        print(kv("nonpositive_size_error", str(exc)))
    try:
        generate_testset(kg, testset_size=2, distributions={"no_such_scenario": 1.0})
    except SynthesizerError as exc:
        print(kv("unknown_scenario_error", str(exc)))
    try:
        generate_testset(kg)  # type: ignore[call-arg]
    except TypeError as exc:
        print(kv("missing_size_error", str(exc)))

    print(section("结论"))
    print("- 三个合成器 name 显式覆写：single_hop_specific / multi_hop_abstract / multi_hop_specific_query_synthesizer。")
    print("- testset_size 必填（无默认值）；num_personas 默认 3；persona 按 index % num_personas 循环分配。")
    print("- 未知场景名抛 SynthesizerError；testset_size 非正抛 ValidationError；缺参数抛 TypeError。")


if __name__ == "__main__":
    main()
