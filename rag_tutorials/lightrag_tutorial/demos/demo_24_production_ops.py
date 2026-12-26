# -*- coding: utf-8 -*-
"""第 24 章 生产化 —— 批量分批导入、并发记账、失败重试、作业队列积压与取消。

演示机制
--------
1. 4 篇文档分两批（2+2）导入，对照 ``MAX_ASYNC`` 并发记账口径；
2. 模拟抽取失败（坏 JSON）→ FAILED 状态与错误文案；删除后重试成功；
3. ``JobQueue`` 队列积压：入队 3 个作业、取消 1 个，按状态列出 pending/processing/canceled；
4. 真实侧并发与超时默认常量（静态口径）。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 并发基线：``lightrag/constants.py`` L113-114（DEFAULT_MAX_ASYNC=4、DEFAULT_MAX_PARALLEL_INSERT=3）；
- embedding 并发：``lightrag/constants.py`` L827（EMBEDDING_FUNC_MAX_ASYNC=8）；
- 超时默认：``lightrag/constants.py`` L841-848（LLM 240s / embedding 30s / rerank 30s）；
- 作业队列：``lightrag/api/lightrag_server.py`` + ``api/routers/``（后台导入作业状态流转）；
- 容量限额：``lightrag/constants.py`` L633-675（pending/文本/请求体上限）。

口径边界：mini 全同步单线程，``max_async`` 仅作为配置口径记账，不起协程、不并发。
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
    JobQueue,
    LLMRole,
    RoleLLM,
    ScriptedLLM,
    create_engine,
)


def _retry_llm(bad: str, good: str) -> RoleLLM:
    return RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: [bad, good]}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [KEYWORDS_LINE]}),
        query=ScriptedLLM({LLMRole.QUERY: [QUERY_ANSWER]}),
    )


def main() -> None:
    print(section("24.1 分批导入：2+2 与并发记账口径"))
    engine, _ = build_engine(insert=False)
    first = engine.insert(CORPUS[:2])
    second = engine.insert(CORPUS[2:])
    print(stat_line(engine))
    print(kv("batch_1", {"documents": first.documents, "chunks": first.chunks, "errors": first.errors}))
    print(kv("batch_2", {"documents": second.documents, "chunks": second.chunks, "errors": second.errors}))
    print(kv("config_max_async", engine.config.max_async))
    print(kv("counters", engine.metrics.counters))

    print(section("24.2 抽取失败 → FAILED → 删除重试成功"))
    bad_json = "不可解析的抽取产物"
    good_json = EXTRACT_BY_DOC["doc-c"]
    ops_engine = create_engine(
        config=Config(workspace="ws-ops", gleaning=0),
        llm=_retry_llm(bad_json, good_json),
    )
    try:
        ops_engine.insert([{"doc_id": "doc-fail", "text": CORPUS[2]["text"]}])
    except ExtractionError as exc:
        print(kv("extract_failed", {"message": str(exc), "code": exc.code}))
    print(kv("failed_record", ops_engine.docstatus.get_status("doc-fail")))

    ops_engine.delete_doc("doc-fail")
    ops_engine.insert([{"doc_id": "doc-fail", "text": CORPUS[2]["text"]}])
    print(kv("retry_success", ops_engine.docstatus.get_status("doc-fail")))
    print(kv("retry_attempts", 1))
    print(kv("final_processed", ops_engine.docstatus.list_by_status("processed")))

    print(section("24.3 作业队列积压与取消"))
    queue = JobQueue()
    j_a = queue.enqueue("doc-a", "insert")
    j_b = queue.enqueue("doc-b", "insert")
    j_c = queue.enqueue("doc-c", "insert")
    queue.next()  # doc-a 进入 processing
    queue.cancel(j_b.id)
    print(kv("all_jobs", queue.list()))
    print(kv("pending", queue.list("pending")))
    print(kv("processing", queue.list("processing")))
    print(kv("canceled", queue.list("canceled")))
    print(kv("queue_depth", queue.count()))

    print(section("24.4 真实侧并发与超时默认常量（静态）"))
    print(kv("concurrency", {
        "max_async": 4,
        "max_parallel_insert": 3,
        "embedding_func_max_async": 8,
        "max_parallel_analyze": 5,
    }))
    print(kv("timeouts", {"llm": 240, "embedding": 30, "rerank": 30}))
    print(kv("capacity_limits", {
        "max_pending_documents": 0,
        "max_texts_per_request": 0,
        "max_document_text_bytes": "5MiB",
        "max_request_body_bytes": "1MiB",
    }))


if __name__ == "__main__":
    main()
