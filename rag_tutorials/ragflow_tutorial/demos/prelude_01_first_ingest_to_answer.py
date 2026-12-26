# -*- coding: utf-8 -*-
"""第零篇 0.4 一份 PDF 从上传到回答的全链路 —— 建租户/知识库 → 上传文档 → 建任务 →
TaskQueue.claim/complete → parse_document → chunk_document → db.add_chunks →
engine.index_chunks → DialogService.ask，最后打印 Answer（text/citations/refused/hits）
与 db.stats()。

真实锚点：internal/ingestion（摄取任务闭环与队列驱动）、internal/parser（解析与分块）、
internal/engine（向量+全文索引写入）、internal/service（会话、检索组装与 prompt 渲染）；
commit 229eb4dc。本案例离线确定性运行：无随机、无时间、集合先排序。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    DialogService,
    MemoryDB,
    MemoryDocEngine,
    ScriptedModel,
    TaskQueue,
    chunk_document,
    chunk_stats,
    parse_document,
)

QUESTION = "铜价上涨对低压线束单价有什么影响"
ANSWER = "铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%，采购通常按季度调价 [ID:0]"


def main() -> None:
    # 1. 建租户与知识库
    db = MemoryDB()
    engine = MemoryDocEngine()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "成本工程知识库", description="成本工程虚构语料")
    print(S.section("0.4.1 建租户与知识库"))
    print(S.kv("tenant", {"id": tenant.id, "name": tenant.name, "api_key": tenant.api_key}))
    print(S.kv("knowledgebase", {
        "id": kb.id, "tenant_id": kb.tenant_id, "name": kb.name,
        "chunk_method": kb.chunk_method, "embedding_model": kb.embedding_model,
        "doc_num": kb.doc_num, "chunk_num": kb.chunk_num, "token_num": kb.token_num,
    }))

    # 2. 上传文档（content 存仓储 doc_content，size 按字符数估算）
    content = ("线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%，"
               "采购通常按季度调价，报价评审需关注铜价联动条款。")
    doc = db.add_document(kb.id, tenant.id, "d_harness", content, type="pdf",
                          parser_id="naive")
    print(S.section("0.4.2 上传文档"))
    print(S.kv("document", {
        "id": doc.id, "kb_id": doc.kb_id, "tenant_id": doc.tenant_id, "name": doc.name,
        "type": doc.type, "size": doc.size, "parser_id": doc.parser_id,
        "status": doc.status, "chunk_count": doc.chunk_count, "token_count": doc.token_count,
    }))

    # 3. 建任务并由 worker 认领、心跳、完成（队列状态机闭环）
    queue = TaskQueue(db, lease_seconds=30, max_retries=3)
    task = queue.enqueue(doc.id, from_page=0, to_page=100000000, priority=0,
                         task_type="parse")
    claimed = queue.claim("w1", now=0)
    queue.heartbeat(task.id, "w1", now=10)
    queue.complete(task.id, "w1", digest="fixture-digest", chunk_ids=[])
    print(S.section("0.4.3 任务队列：claim → heartbeat → complete"))
    after = db.get_task(task.id)
    print(S.kv("task", {
        "id": after.id, "doc_id": after.doc_id, "task_type": after.task_type,
        "status": after.status, "progress": round(after.progress, 4),
        "retry_count": after.retry_count, "digest": after.digest,
    }))

    # 4. DeepDoc 解析（分页 / 块分类 / 表格归并 / OCR 回退）
    parsed = parse_document(content)
    print(S.section("0.4.4 DeepDoc 解析"))
    print(S.kv("parsed", {
        "page_count": parsed.page_count, "blocks": len(parsed.blocks),
        "tables": len(parsed.tables), "ocr_fixed": parsed.ocr_fixed,
        "ocr_failed": parsed.ocr_failed,
    }))
    print(S.kv("block_types", sorted({b.type for b in parsed.blocks})))

    # 5. 分块（naive 窗口模板，token 估算确定性）
    chunks = chunk_document(doc, parsed, chunk_token_num=96, overlap=16)
    print(S.section("0.4.5 分块"))
    print(S.kv("chunk_stats", chunk_stats(chunks)))
    for c in chunks:
        print(S.kv("chunk", S.chunk_brief(c)))

    # 6. 写回仓储与文档引擎（向量 + 倒排同时入库）
    db.add_chunks(kb.id, doc.id, chunks)
    engine.index_chunks(chunks)
    print(S.section("0.4.6 仓储与引擎写入"))
    print(S.kv("engine", {"count": engine.count(), "stats": engine.stats()}))

    # 7. 对话问答：检索 → 阈值判断 → 模型生成 → 引用标注 → 落历史
    model = ScriptedModel(rules=[("铜价", ANSWER)], default="知识库暂未覆盖该问题。")
    service = DialogService(db, engine, model, kb_ids=[kb.id])
    conv = service.create_conversation(tenant.id, [kb.id])
    answer = service.ask(conv.id, QUESTION)
    print(S.section("0.4.7 DialogService.ask"))
    print(S.kv("answer", {
        "question": answer.question, "text": answer.text, "refused": answer.refused,
        "hits": answer.hits, "rewritten_query": answer.rewritten_query,
    }))
    citations = [{
        "chunk_id": c.chunk_id, "doc_name": c.doc_name, "page_num": c.page_num,
        "score": round(float(c.score), 4), "content": c.content,
    } for c in answer.citations]
    print(S.kv("citations", citations))

    # 8. 仓储全局统计
    print(S.section("0.4.8 仓储统计 db.stats()"))
    print(S.kv("stats", db.stats()))


if __name__ == "__main__":
    main()
