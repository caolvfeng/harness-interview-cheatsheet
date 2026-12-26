# -*- coding: utf-8 -*-
"""demos/_support.py —— 32 个 RAGFlow 案例共用的运行环境、成本工程语料、快照工具与小工厂。

设计要点：
1. 只依赖标准库 + ``mini_ragflow``（零第三方依赖）。真实 RAGFlow 服务端是 Go（commit 229eb4dc），
   没有可 import 的 Python 运行侧，因此这里不提供 ``real_available()/real_ns()``；
   对照阅读走真实源码锚点（讲义里的 ``{{include:real:...}}``）。
2. 全部离线、全部确定性：无 random、无时间、无 uuid；集合迭代前先 ``sorted()``。
3. 输出归一化：UUID / 32 位 hex / ISO 时间戳 / 绝对路径替换成占位符，
   保证任何机器、任何时刻快照字节一致。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "outputs" / "_work"
EXPECTED = ROOT / "outputs" / "expected"
ENGINE_DIM = 64

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?")


# ───────────────────────────── 输出与快照 ─────────────────────────────

def fresh_dir(name: str) -> Path:
    d = WORK / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


def section(title: str) -> str:
    """返回一个可直接 print 的小节标题行。"""
    return f"\n== {title} =="


def kv(key: str, value: Any) -> str:
    """返回一个可直接 print 的键值行（value 走 dumps，保证确定性）。"""
    return f"- {key}: {dumps(value)}"


def normalize(text: str) -> str:
    out = text.replace("\r\n", "\n")
    for p in (str(WORK), str(ROOT)):
        q = p.replace("\\", "/")
        tag = "<ROOT>" if p.endswith("ragflow_tutorial") else "<WORK>"
        out = out.replace(q, tag).replace(p, tag)
    out = _UUID_RE.sub("<UUID>", out)
    out = _HEX32_RE.sub("<HEX32>", out)
    out = _TS_RE.sub("<TS>", out)
    return out.rstrip() + "\n"


def snapshot_path(stem: str) -> Path:
    return EXPECTED / f"{stem}.txt"


# ───────────────────────────── 固定语料（6 篇，成本工程虚构） ─────────────────────────────

COST_CORPUS: list[dict[str, Any]] = [
    {"key": "d_harness", "cat": "线束", "dept": "采购", "year": 2026,
     "text": "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%，采购通常按季度调价，报价评审需关注铜价联动条款。"},
    {"key": "d_alum", "cat": "材料", "dept": "材料", "year": 2025,
     "text": "材料选型：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%，综合成本要看轻量化收益与焊接工艺。"},
    {"key": "d_bom", "cat": "BOM", "dept": "成本", "year": 2026,
     "text": "BOM 成本测算：整车 BOM 中电子电器占比提升到 35%，其中域控制器与传感器是主要增量，测算要区分硬件与软件。"},
    {"key": "d_quote", "cat": "报价", "dept": "采购", "year": 2026,
     "text": "供应商报价分析：报价差异常来自良率假设与年降条款，比价前要先对齐料号、税费与年降，再比较单价与工艺费。"},
    {"key": "d_pred", "cat": "预测", "dept": "成本", "year": 2026,
     "text": "成本预测：碳酸锂价格回落后，动力电池包的季度成本预测下调 8%，对应整车毛利改善，预测模型输入为历史 BOM 与锂价。"},
    {"key": "d_logi", "cat": "物流", "dept": "采购", "year": 2025,
     "text": "包装物流：出口件改用可循环包装，单个零件包装成本下降 0.35 元，但返空运费需要另算，物流费率按距离与体积分档。"},
]


def corpus_items() -> list[dict[str, Any]]:
    return [dict(x) for x in COST_CORPUS]


def corpus_names() -> list[str]:
    """语料在知识库里的文档名（也是 doc key）。"""
    return [x["key"] for x in COST_CORPUS]


# ───────────────────────────── 小工厂：一键建库、摄取、分块、入库 ─────────────────────────────

class Fixture:
    """一次「建租户 → 建知识库 → 摄取 6 篇语料 → 分块 → 入引擎」的完整结果。

    属性：db / tenant / kb / engine / docs（key → Document）/ chunks（全部 Chunk，按创建顺序）。
    方法：chunks_of(key) / chunk_ids(key) / doc_of(key)。
    """

    def __init__(self, db, tenant, kb, engine, docs, chunks):
        self.db = db
        self.tenant = tenant
        self.kb = kb
        self.engine = engine
        self.docs = docs
        self.chunks = chunks

    def chunks_of(self, key: str):
        doc = self.docs[key]
        return [c for c in self.chunks if c.doc_id == doc.id]

    def chunk_ids(self, key: str) -> list[str]:
        return [c.id for c in self.chunks_of(key)]

    def doc_of(self, key: str):
        return self.docs[key]


def ingest_doc(
    db,
    engine,
    tenant_id: str,
    kb_id: str,
    key: str,
    content: str,
    *,
    parser_id: str = "naive",
    parser_config: dict | None = None,
    chunk_token_num: int = 96,
    overlap: int = 16,
    doc_type: str = "pdf",
):
    """写一篇文档 → DeepDoc 解析 → 按模板分块 → 写回 MemoryDB → 入 MemoryDocEngine。

    返回 ``(doc, chunks)``。分块模板缺省取 ``doc.parser_id``。
    """
    from mini_ragflow import chunk_document, parse_document

    doc = db.add_document(kb_id, tenant_id, key, content, type=doc_type,
                          parser_id=parser_id, parser_config=parser_config)
    parsed = parse_document(content)
    chunks = chunk_document(doc, parsed, chunk_token_num=chunk_token_num, overlap=overlap)
    db.add_chunks(kb_id, doc.id, chunks)
    engine.index_chunks(chunks)
    return doc, chunks


def build_fixture(
    tenant_name: str = "成本工程部",
    kb_name: str = "成本工程知识库",
    items: Sequence[dict[str, Any]] | None = None,
    *,
    chunk_method: str = "naive",
    chunk_token_num: int = 96,
    overlap: int = 16,
) -> Fixture:
    """一键搭建演示用知识库：1 租户 + 1 知识库 + 6 篇语料（或传入 items）。"""
    from mini_ragflow import MemoryDB, MemoryDocEngine

    db = MemoryDB()
    engine = MemoryDocEngine()
    tenant = db.create_tenant(tenant_name)
    kb = db.create_knowledgebase(tenant.id, kb_name, chunk_method=chunk_method)
    docs: dict[str, Any] = {}
    all_chunks: list[Any] = []
    for item in (items if items is not None else COST_CORPUS):
        doc, chunks = ingest_doc(db, engine, tenant.id, kb.id, item["key"], item["text"],
                                 parser_id=chunk_method, chunk_token_num=chunk_token_num, overlap=overlap)
        docs[item["key"]] = doc
        all_chunks.extend(chunks)
    return Fixture(db, tenant, kb, engine, docs, all_chunks)


def chunk_brief(chunk) -> dict[str, Any]:
    """Chunk 的快照友好摘要（不带 64 维向量）。"""
    return {
        "id": chunk.id, "doc_name": chunk.doc_name, "page_num": chunk.page_num,
        "tokens": chunk.tokens, "title_path": chunk.title_path,
        "content": chunk.content,
    }


def hits_brief(hits: Iterable) -> list[dict[str, Any]]:
    """``[(Chunk, score), ...]`` → 快照友好列表。"""
    out = []
    for chunk, score in hits:
        out.append({"id": chunk.id, "doc_name": chunk.doc_name, "score": round(float(score), 4),
                    "content": chunk.content})
    return out


__all__ = [
    "ROOT", "WORK", "EXPECTED", "ENGINE_DIM", "fresh_dir", "dumps", "section", "kv", "normalize", "snapshot_path",
    "COST_CORPUS", "corpus_items", "corpus_names", "Fixture", "ingest_doc", "build_fixture",
    "chunk_brief", "hits_brief",
]