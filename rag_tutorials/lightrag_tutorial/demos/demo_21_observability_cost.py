# -*- coding: utf-8 -*-
"""第 21 章 可观测与成本 —— 计数器、token 记账、重试事件与失败恢复。

演示机制
--------
1. 正常导入后 ``Metrics`` 计数器读数；LLM 角色路由与 token 用量汇总；
2. 一次 mix 查询的成本记账（prompt/response token、命中实体/关系/片段数）；
3. 模拟抽取失败：文档落 FAILED 状态并记录错误文案；手工 emit ``EVENT_RETRY`` 与
   进度事件；删除后重试成功，统计重试次数与最终成功计数。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 指标记账：``lightrag/pipeline_metrics.py``（计数器 / 直方图 / 进度事件）；
- 指标端点：``lightrag/api/metrics.py``（GET /metrics 同源读数）；
- 超时默认：``lightrag/constants.py`` L841-848（LLM 240s / embedding 30s / rerank 30s）；
- 重试判定：``lightrag/llm/_rate_limit_retry.py``（瞬态状态码退避重试，预算超限不重试）。

口径边界：mini 指标全部在内存字典 / 列表；事件按记录顺序保留；不接 Prometheus，不联网。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import (  # noqa: E402
    CORPUS,
    EXTRACT_BY_DOC,
    KEYWORDS_LINE,
    QUERY_ANSWER,
    build_engine,
    section,
    kv,
    stat_line,
)
from mini_lightrag import (  # noqa: E402
    Config,
    ExtractionError,
    LLMRole,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
    create_engine,
)
from mini_lightrag.observability import (  # noqa: E402
    EVENT_EXTRACTION,
    EVENT_PROGRESS,
    EVENT_RETRY,
)


def _retry_llm(bad: str, good: str) -> RoleLLM:
    return RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: [bad, good]}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [KEYWORDS_LINE]}),
        query=ScriptedLLM({LLMRole.QUERY: [QUERY_ANSWER]}),
    )


def main() -> None:
    print(section("21.1 导入后计数器与 LLM 记账"))
    engine, stats = build_engine()
    print(stat_line(engine))
    print(kv("counters", engine.metrics.counters))
    print(kv("documents_pending", engine.metrics.counter("documents_pending")))
    print(kv("documents_processed", engine.metrics.counter("documents_processed")))
    print(kv("llm_token_usage", engine.llm.token_usage))
    print(kv("llm_summary", engine.llm.summary()))

    print(section("21.2 一次 mix 查询的成本记账"))
    result = engine.query("星舟物流的冷链专线与客户配送合同是怎样的？", QueryParam(mode="mix", top_k=10))
    print(kv("query_cost", result.cost.__dict__))
    print(kv("context_token_estimate", result.context.token_estimate))
    print(kv("context_dropped", result.context.dropped))

    print(section("21.3 抽取失败 → FAILED → 重试事件 → 恢复成功"))
    bad_json = "这不是可解析的抽取产物"
    good_json = EXTRACT_BY_DOC["doc-b"]
    failed_engine = create_engine(
        config=Config(workspace="ws-retry", gleaning=0),
        llm=_retry_llm(bad_json, good_json),
    )
    try:
        failed_engine.insert([{"doc_id": "doc-x", "text": CORPUS[1]["text"]}])
    except ExtractionError as exc:
        print(kv("extract_failed", {"message": str(exc), "code": exc.code}))
    failed_record = failed_engine.docstatus.get_status("doc-x")
    print(kv("failed_status", failed_record))

    # 手工 emit 重试与进度事件（对应真实侧 pipeline 历史环记录）。
    failed_engine.metrics.record(EVENT_EXTRACTION, doc_id="doc-x", stage="extract", attempt=1)
    failed_engine.metrics.record(EVENT_RETRY, doc_id="doc-x", attempt=1, stage="extract")
    failed_engine.metrics.set_progress("doc-x", percent=100, stage="retry-extract")
    print(kv("events", failed_engine.metrics.snapshot()["events"]))

    # 重试：先清理失败文档，再用同 doc_id 重插（第二条抽取响应已预置为合法 JSON）。
    failed_engine.delete_doc("doc-x")
    failed_engine.insert([{"doc_id": "doc-x", "text": CORPUS[1]["text"]}])
    retried = failed_engine.docstatus.get_status("doc-x")
    print(kv("retry_success_status", retried))
    print(kv("retry_attempts", 1))
    print(kv("final_success_count", failed_engine.docstatus.count()))
    print(kv("retry_counters", failed_engine.metrics.counters))

    print(section("21.4 真实侧超时与并发默认口径（静态）"))
    print(kv("timeouts", {"llm": 240, "embedding": 30, "rerank": 30}))
    print(kv("concurrency", {"max_async": 4, "max_parallel_insert": 3, "embedding_func_max_async": 8}))


if __name__ == "__main__":
    main()
