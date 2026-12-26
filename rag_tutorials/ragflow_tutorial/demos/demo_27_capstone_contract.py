# -*- coding: utf-8 -*-
"""第 27 章 综合案例 —— 一份「采购合同要点」文档全链路：上传 → 队列 → 解析 → 分块 → 编译 → 检索 → 对话 → 跨租户隔离。

真实锚点：internal/ingestion（摄取任务队列）、internal/deepdoc（解析）、internal/parser（分块）、
internal/agentic_rag（知识编译）、internal/service（会话与回答）；commit 229eb4dc。
文档含表格、QA 段落与 OCR 错字；离线确定性运行。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    DialogService,
    KnowledgeCompiler,
    MemoryDB,
    MemoryDocEngine,
    PermissionDeniedError,
    ScriptedModel,
    TaskQueue,
    chunk_document,
    parse_document,
)

CONTRACT = (
    "# 采购合同要点\n"
    "合同编号：HT-2026-001，供方为线束供应商，采购方为整车成本工程部。\n"
    "| 料号 | 单价（元） | 年降条款 |\n"
    "| HX-101 | 12.50 | 年降 5% |\n"
    "| HX-102 | 18.00 | 年降 3% |\n"
    "问：线束料号 HX-101 的单价是多少？\n"
    "答：HX-101 单价 12.50 元，年降条款 5%。\n"
    "\f# 交付与验收\n"
    "交付周期为合同生效后 30 天，包装采用可循环包装，不良率超过 2% 时供方承担退换。\n"
    "铜介[OCR]波动时按季度联动调价，良宰[OCR]统计以批次检验为准。\n"
    "\f# 付款与违约\n"
    "付款账期 60 天，逾期违约金按日万分之三计算；电池件不在本合同范围内。\n"
    "问：逾期违约金如何计算？\n"
    "答：逾期违约金按日万分之三计算。\n"
)


def main() -> None:
    db = MemoryDB()
    engine = MemoryDocEngine()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "合同知识库")

    print(S.section("27.1 上传文档"))
    doc = db.add_document(kb.id, tenant.id, "采购合同要点.pdf", CONTRACT)
    print(S.kv("document", {"id": doc.id, "kb_id": doc.kb_id, "tenant_id": doc.tenant_id,
                             "type": doc.type, "size": doc.size}))

    print(S.section("27.2 任务入队与认领"))
    queue = TaskQueue(db)
    task = queue.enqueue(doc.id, task_type="parse")
    enqueued_status = task.status
    claimed = queue.claim("worker-1")
    print(S.kv("task", {"id": task.id, "doc_id": task.doc_id, "enqueued": enqueued_status,
                        "claimed_by": "worker-1", "claimed_status": claimed.status}))

    print(S.section("27.3 DeepDoc 解析（表格 / 块 / OCR 计数）"))
    parsed = parse_document(CONTRACT, ocr=True)
    print(S.kv("parsed", {"page_count": parsed.page_count, "tables": len(parsed.tables),
                          "blocks": len(parsed.blocks), "ocr_fixed": parsed.ocr_fixed,
                          "ocr_failed": parsed.ocr_failed}))
    for table in parsed.tables:
        print(S.kv("table", {"page": table.page_no, "rows": table.rows}))

    print(S.section("27.4 分块"))
    chunks = chunk_document(doc, parsed, chunk_token_num=96, overlap=16)
    db.add_chunks(kb.id, doc.id, chunks)
    engine.index_chunks(chunks)
    for chunk in chunks:
        print(S.kv("chunk", S.chunk_brief(chunk)))

    print(S.section("27.5 知识编译：文档摘要 + 知识库 wiki / 图 / 树"))
    compiler = KnowledgeCompiler(model=None)
    doc_compile = compiler.compile_document(parsed, chunks)
    kb_compile = compiler.compile([doc_compile], chunks, kb.id)
    print(S.kv("doc_compile", doc_compile))
    print(S.kv("kb_compile_stats", kb_compile.stats))

    print(S.section("27.6 检索命中"))
    hits = engine.search("HX-101 单价 年降", [kb.id], top_k=5)
    for hit in S.hits_brief(hits):
        print(S.kv("hit", hit))

    print(S.section("27.7 对话服务回答（含引用）"))
    model = ScriptedModel(rules=[
        ("HX-101", "HX-101 单价 12.50 元，年降条款 5%。[ID:0]"),
    ], default="。")
    dialog = DialogService(db, engine, model, [kb.id])
    conv = dialog.create_conversation(tenant.id, [kb.id])
    answer = dialog.ask(conv.id, "线束料号 HX-101 的单价是多少？")
    print(S.kv("answer", {"text": answer.text, "refused": answer.refused,
                           "hits": answer.hits, "question": answer.question}))
    print(S.kv("citations", [
        {"chunk_id": c.chunk_id, "doc_name": c.doc_name, "page_num": c.page_num,
         "score": round(c.score, 4)} for c in answer.citations
    ]))

    print(S.section("27.8 第二租户隔离：跨租户取文档被拒 + 空知识库拒答"))
    tenant_b = db.create_tenant("研发中心")
    kb_b = db.create_knowledgebase(tenant_b.id, "研发知识库")
    try:
        db.get_document(doc.id, tenant_b.id)
        verdict = {"blocked": False, "error_code": None, "message": None}
    except PermissionDeniedError as exc:
        verdict = {"blocked": True, "error_code": exc.code, "message": str(exc)}
    print(S.kv("cross_tenant", verdict))
    engine_b = MemoryDocEngine()
    dialog_b = DialogService(db, engine_b, model, [kb_b.id])
    conv_b = dialog_b.create_conversation(tenant_b.id, [kb_b.id])
    answer_b = dialog_b.ask(conv_b.id, "HX-101 单价是多少？")
    print(S.kv("tenant_b_answer", {"refused": answer_b.refused, "text": answer_b.text,
                                   "hits": answer_b.hits}))


if __name__ == "__main__":
    main()
