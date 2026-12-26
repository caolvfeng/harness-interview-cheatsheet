# -*- coding: utf-8 -*-
"""demo_12_retrieval_eval —— 第 12 章：检索评测接入（日志 → 样本 → 指标）。

展示什么：
1. 把「检索服务日志」（query / hits / expected_chunks）映射为评测样本，用
   ``column_map={"user_input": "query", "retrieved_contexts": "hits"}``（方向
   {标准列: 用户列名}）交给 ``evaluate`` 跑 ContextPrecision；
2. 分块粒度对照：同一段文档切成 1 块 vs 拆 2 块只取回 top-1，ContextRecall 的差异；
3. 检索评测在评测链路中的接入位点表（mini 函数 / 真实侧对应入口）；
4. ``batch_size=2`` 与默认 ``batch_size=None`` 两种跑法结果逐分一致。

对应讲义：第 12 章 §三、§四；真实锚点对照 ``src/ragas/evaluation.py``、
``src/ragas/validation.py#L14-L20``（column_map 方向）。

口径边界：mini 的 ``EvaluationDataset.from_list`` 只接受 schema 标准列名，日志行在本地
先经适配器对齐到标准列；真实侧 ``evaluate`` 可直接按 ``column_map`` 搬运用户列名，二者
方向一致（标准列 → 用户列名，内部反转）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import DOC_TEXT, kv, make_dataset, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    ContextRecall,
    EvaluationDataset,
    SingleTurnSample,
    evaluate,
)

#: 检索服务日志：query=用户问题，hits=检索命中文本，expected_chunks=期望命中的参考块。
LOG_ROWS = [
    {"query": "冷链专线连接哪两座城市？", "hits": [DOC_TEXT["doc-b"]],
     "expected_chunks": [DOC_TEXT["doc-b"]]},
    {"query": "分拣线每天处理多少包裹？", "hits": [DOC_TEXT["doc-a"]],
     "expected_chunks": [DOC_TEXT["doc-a"]]},
    {"query": "云岭生鲜的配送时效是什么？", "hits": [DOC_TEXT["doc-c"]],
     "expected_chunks": [DOC_TEXT["doc-c"]]},
]

#: 分块粒度对照用参考句（两个 claim，分属两块）。
CHUNK_REFERENCE = "冷链专线连接广州与深圳。冷藏车厢温控二到八摄氏度。"
FIRST_CHUNK = "星舟物流开通了华南冷链专线，连接广州与深圳。"
SECOND_CHUNK = "华南冷链专线使用冷藏车厢，温控范围为二到八摄氏度。"


def logs_to_dataset(rows: list[dict]) -> EvaluationDataset:
    """把日志行适配为单轮样本（mini from_list 只认标准列，本地完成列名对齐）。"""
    return EvaluationDataset([
        SingleTurnSample(
            user_input=row["query"],
            retrieved_contexts=row["hits"],
            reference_contexts=row["expected_chunks"],
        )
        for row in rows
    ])


def main() -> None:
    print("demo_12_retrieval_eval — 检索日志接入评测链路")

    print(section("1. 日志行 → 样本：column_map 标准列 → 用户列名"))
    dataset = logs_to_dataset(LOG_ROWS)
    result = evaluate(
        dataset,
        metrics=["context_precision"],
        column_map={"user_input": "query", "retrieved_contexts": "hits"},
    )
    for index, row in enumerate(LOG_ROWS):
        print(kv(f"log_{index}", {"query": row["query"], "hits": len(row["hits"])}))
    print(kv("scores", result.scores))
    print(kv("aggregate", {k: round(v, 6) for k, v in result.aggregate().items()}))

    print(section("2. 分块粒度：1 块 vs 2 块只取回 top-1 的 ContextRecall 差异"))
    one_chunk = SingleTurnSample(
        user_input="冷链专线与温控是怎样的？",
        retrieved_contexts=[DOC_TEXT["doc-b"]],
        reference=CHUNK_REFERENCE,
    )
    two_chunk_top1 = SingleTurnSample(
        user_input="冷链专线与温控是怎样的？",
        retrieved_contexts=[FIRST_CHUNK],  # 两块只取回第 1 块
        reference=CHUNK_REFERENCE,
    )
    one_result = ContextRecall().score(one_chunk)
    two_result = ContextRecall().score(two_chunk_top1)
    print(kv("one_chunk", {"score": one_result.score, "metadata": one_result.metadata}))
    print(kv("two_chunk_top1", {"score": two_result.score, "metadata": two_result.metadata}))
    print(kv("score_diff", round(one_result.score - two_result.score, 6)))

    print(section("3. 检索评测接入位点表"))
    access_points = [
        {"接入点": "检索服务日志接入", "mini 函数": "evaluate(dataset, metrics=['context_precision'], column_map=...)",
         "真实侧入口": "evaluate(column_map=...)，日志列名经 validation.py 搬运到标准列"},
        {"接入点": "分块 / 召回对齐", "mini 函数": "ContextRecall(reference, retrieved_contexts)",
         "真实侧入口": "LLMContextRecall / NonLLMContextRecall（列契约见 _context_recall.py）"},
        {"接入点": "批量并发与分批", "mini 函数": "evaluate(..., batch_size=2)",
         "真实侧入口": "Executor + RunConfig(max_workers=16, timeout=180)"},
        {"接入点": "失败降级", "mini 函数": "evaluate(..., raise_exceptions=False)",
         "真实侧入口": "evaluate 默认 raise_exceptions=False，失败行记 NaN（P3-1）"},
    ]
    for point in access_points:
        print(kv("row", point))

    print(section("4. batch_size=2 与默认 batch_size=None 结果一致"))
    ds = make_dataset()
    batched = evaluate(ds, metrics=["context_recall"], batch_size=2)
    default = evaluate(ds, metrics=["context_recall"], batch_size=None)
    print(kv("batch_2", batched.scores))
    print(kv("batch_default", default.scores))
    print(kv("scores_equal", batched.scores == default.scores))

    print(section("结论"))
    print("- 检索评测接在召回层之后：日志字段经列名映射对齐到 user_input / retrieved_contexts / reference_contexts。")
    print("- 分块粒度直接影响 recall：块过细且 top-k 回收有限时，落不到保留块里的 claim 被判漏答。")
    print("- 分批 batch_size 只影响调度节奏，不改变逐样本分数；失败默认降级为 NaN，不中断整批评测。")


if __name__ == "__main__":
    main()
