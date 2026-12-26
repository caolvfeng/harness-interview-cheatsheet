# -*- coding: utf-8 -*-
"""demo_04_judge_config —— 第 4 章：ScriptedJudge 取数优先级、HashEmbedding 与 TokenUsage。

展示什么
--------
1. ``ScriptedJudge`` 四级取数优先级：``(role, key)`` 队列 → ``key`` 角色桶 →
   ``role`` 桶 → 位置列表；脚本耗尽抛 ``JudgeScriptExhausted``；
2. ``HashEmbedding(64)`` 确定性：同文本两次嵌入一致、向量长度、自余弦、零向量与维度校验；
3. ``TokenUsage`` 同模型相加与不同模型相加抛 ``ValidationError``；默认 judge 接入 evaluate。

对应讲义：第 4 章「结果模型与 Judge 配置（LLM / Embedding / Prompt / Cost / Cache）」。
真实锚点：``src/ragas/llms/base.py``（BaseRagasLLM）、``src/ragas/embeddings/base.py``、
``src/ragas/cost.py``（TokenUsage L15-L28）；mini 镜像：``mini_ragas/judge.py``。
口径说明：mini judge 不调模型，按脚本出队；哈希嵌入为 token 分桶向量，非真实 embedding 模型。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import agg_line, default_judge, kv, make_dataset, make_embeddings, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    HashEmbedding,
    JudgeScriptExhausted,
    ScriptedJudge,
    TokenUsage,
    ValidationError,
    cosine,
    evaluate,
    round6,
)


def main() -> None:
    print("demo_04_judge_config — 脚本化 judge 取数优先级、哈希嵌入与 token 用量")

    print(section("4.1 四级取数优先级（每级一个最小 judge）"))
    pair_judge = ScriptedJudge({("answer_relevancy", "0"): ["pair-hit"]})
    print(kv("pair_bucket", pair_judge.generate(role="answer_relevancy", key="0")))

    key_judge = ScriptedJudge({"0": ["key-hit"]})
    print(kv("key_bucket", key_judge.generate(role="other", key="0")))

    role_judge = ScriptedJudge({"default": ["role-hit"]})
    print(kv("role_bucket", role_judge.generate()))

    list_judge = ScriptedJudge(["list-hit"])
    print(kv("order_list", list_judge.generate()))

    print(section("4.2 脚本耗尽：第二次取数抛 JudgeScriptExhausted"))
    exhausted = ScriptedJudge(["only-one"])
    print(kv("first_call", exhausted.generate()))
    try:
        exhausted.generate()
    except JudgeScriptExhausted as exc:
        print(kv("exhausted_error", str(exc)))

    print(section("4.3 HashEmbedding(64)：确定性与余弦口径"))
    emb = HashEmbedding(64)
    vector_a = emb.embed("星舟物流的冷藏车厢")
    vector_b = emb.embed("星舟物流的冷藏车厢")
    print(kv("dim", len(vector_a)))
    print(kv("deterministic", vector_a == vector_b))
    print(kv("first_8_components", [round6(x) for x in vector_a[:8]]))
    print(kv("self_cosine", round6(cosine(vector_a, vector_a))))
    zero = emb.embed("")
    print(kv("zero_vector_len", len(zero)))
    print(kv("zero_vector_all_zero", all(component == 0.0 for component in zero)))
    print(kv("zero_cosine", round6(cosine(zero, zero))))
    try:
        cosine(vector_a, emb.embed("冷藏车厢")[:32])
    except ValidationError as exc:
        print(kv("dim_mismatch_error", str(exc)))

    print(section("4.4 TokenUsage 相加：同模型累加，不同模型抛 ValidationError"))
    total = TokenUsage(10, 5, "m") + TokenUsage(3, 1, "m")
    print(kv("same_model_add", total.to_dict()))
    try:
        TokenUsage(1, 1, "model-a") + TokenUsage(1, 1, "model-b")
    except ValidationError as exc:
        print(kv("different_model_error", str(exc)))

    print(section("4.5 默认脚本化 judge 接入 evaluate（与 prelude_01 同口径）"))
    result = evaluate(make_dataset(), judge=default_judge(), embeddings=make_embeddings())
    print(agg_line(result))

    print(section("结论"))
    print("- 取数优先级：(role, key) → key 桶 → role 桶 → 位置列表；全部耗尽抛 JudgeScriptExhausted，不静默返回空串。")
    print("- HashEmbedding 同文本两次嵌入逐字节一致；自余弦为 1.0，零向量余弦为 0.0，维度不一致抛 ValidationError。")
    print("- TokenUsage 仅同 model 可相加；不同 model 相加抛 ValidationError（真实侧 cost.py 同口径）。")


if __name__ == "__main__":
    main()
