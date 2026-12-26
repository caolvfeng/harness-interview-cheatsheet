# -*- coding: utf-8 -*-
"""第 28 章 失败复盘 —— 四类故障各按「现象 → 根因 → 修复」三段复盘，并给出前后对照数据。

真实锚点：internal/parser/splitter（分块模板）、internal/deepdoc（OCR 回退）、
internal/rag（阈值过滤与 rerank）；commit 229eb4dc。
四类故障：表格被 naive 切碎、OCR 错字检索不中、模板选错丢 title_path、引用错位。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    MemoryDB,
    MemoryDocEngine,
    OCR_GLYPHS,
    chunk_document,
    parse_document,
)


def _doc(db, engine, tenant_id, kb_id, name, content, parser_id="naive"):
    doc = db.add_document(kb_id, tenant_id, name, content, parser_id=parser_id)
    parsed = parse_document(content)
    chunks = chunk_document(doc, parsed)
    db.add_chunks(kb_id, doc.id, chunks)
    engine.index_chunks(chunks)
    return doc, parsed, chunks


def failure_table() -> None:
    db = MemoryDB()
    engine = MemoryDocEngine()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "复盘知识库")

    # (a) 表格被 naive 切碎
    print(S.section("28.1 故障 a：表格被 naive 模板切碎"))
    table_content = (
        "# 报价表\n"
        "| 料号 | 单价（元） | 年降条款 |\n"
        "| HX-101 | 12.50 | 年降 5% |\n"
        "| HX-102 | 18.00 | 年降 3% |\n"
    )
    doc_a = db.add_document(kb.id, tenant.id, "报价表.pdf", table_content)
    parsed_a = parse_document(table_content)
    naive_chunks = chunk_document(doc_a, parsed_a, method="naive")
    table_chunks = chunk_document(doc_a, parsed_a, method="table")
    print(S.kv("现象", "naive 按 token 窗口切文本，表格行不进块，表格单价信息整体丢失"))
    print(S.kv("根因", "naive 模板不识别表格结构，行内单元格没有表头上下文"))
    print(S.kv("修复", "改用 table 分块模板：每个数据行配表头前缀成块"))
    print(S.kv("before_naive", [c.content for c in naive_chunks]))
    print(S.kv("after_table", [c.content for c in table_chunks]))

    # (b) OCR 错字导致检索不中
    print(S.section("28.2 故障 b：OCR 错字导致检索不中"))
    raw = "铜介波动时按季度联动调价，良宰统计以批次检验为准。"
    repaired = raw
    for wrong, right in OCR_GLYPHS.items():
        repaired = repaired.replace(wrong, right)
    parsed_off = parse_document(raw, ocr=False)
    parsed_on = parse_document(raw, ocr=True)
    print(S.kv("现象", "原文错字「铜介 / 良宰」，查询「铜价 / 良率」时字面不匹配"))
    print(S.kv("根因", "扫描件 OCR 字形错误未纠正，倒排索引里留下的是错字 token"))
    print(S.kv("修复", "OCR 回退按字形映射表纠正（OCR_GLYPHS：铜介→铜价、良宰→良率）"))
    print(S.kv("before", {"raw": raw, "ocr_false_blocks": [b.text for b in parsed_off.blocks]}))
    print(S.kv("after", {"repaired": repaired, "ocr_true_blocks": [b.text for b in parsed_on.blocks]}))

    # (c) 模板选错导致 title_path 丢失
    print(S.section("28.3 故障 c：分块模板选错导致 title_path 丢失"))
    heading_content = (
        "# 第一章 报价\n"
        "## 1.1 单价\n"
        "线束单价随铜价调整。\n"
        "## 1.2 年降\n"
        "年降条款为 5%。\n"
    )
    doc_c = db.add_document(kb.id, tenant.id, "手册.pdf", heading_content)
    parsed_c = parse_document(heading_content)
    naive_c = chunk_document(doc_c, parsed_c, method="naive")
    manual_c = chunk_document(doc_c, parsed_c, method="manual")
    print(S.kv("现象", "naive 块的 title_path 为空，层级标题没有随块沉淀"))
    print(S.kv("根因", "naive 不维护标题层级栈，标题只作为普通文本被窗口切开"))
    print(S.kv("修复", "手册/书籍类文档改用 manual（或 book）模板，按 #/## 层级切分并写 title_path"))
    print(S.kv("before_naive", [{"title_path": c.title_path, "content": c.content} for c in naive_c]))
    print(S.kv("after_manual", [{"title_path": c.title_path, "content": c.content} for c in manual_c]))

    # (d) 引用错位：低阈值引到不相关文档
    print(S.section("28.4 故障 d：引用错位 —— 阈值过低引到不相关文档"))
    fx = S.build_fixture()
    query = "线束 铜价 调价"
    loose = fx.engine.search(query, [fx.kb.id], top_k=5, similarity_threshold=0.0)
    strict = fx.engine.search(query, [fx.kb.id], top_k=5, similarity_threshold=0.15)
    reranked = fx.engine.search(query, [fx.kb.id], top_k=5, rerank=True)
    print(S.kv("现象", "阈值 0.0 时 d_quote / d_pred / d_alum / d_logi 等不相关块进入召回"))
    print(S.kv("根因", "融合分数未过滤，低相关度块被当作引用依据，答案溯源错位"))
    print(S.kv("修复", "提高 similarity_threshold 过滤弱相关块；开启 rerank 按覆盖度重排"))
    print(S.kv("before_threshold_0", S.hits_brief(loose)))
    print(S.kv("after_threshold_0_15", S.hits_brief(strict)))
    print(S.kv("after_rerank", S.hits_brief(reranked)))


def main() -> None:
    failure_table()


if __name__ == "__main__":
    main()
