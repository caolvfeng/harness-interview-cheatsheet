#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_03_metadata_filters.py —— 第 3 章 Metadata 与过滤：从字段到过滤器

对应章节：第 3 章（MetadataFilter / MetadataFilters / FilterOperator / FilterCondition）
真实源码：llama-index-core/llama_index/core/vector_stores/types.py
mini 模块：mini_llamaindex/stores.py（MetadataFilter / MetadataFilters / FilterOperator）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_03_metadata_filters.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_documents, DeterministicEmbedding, ScriptedLLM  # noqa: E402

import llama_index.core as lc  # noqa: E402
from llama_index.core.schema import Document as RealDocument, MetadataMode  # noqa: E402
from llama_index.core.node_parser import SentenceSplitter as RealSplitter  # noqa: E402
from llama_index.core.vector_stores.types import (  # noqa: E402
    MetadataFilter as RealMF,
    MetadataFilters as RealMFS,
    FilterOperator as RealOp,
    FilterCondition as RealCond,
)

from mini_llamaindex import (  # noqa: E402
    Document as MiniDocument,
    MockEmbedding,
    Settings as MiniSettings,
    SentenceSplitter as MiniSplitter,
    VectorStoreIndex as MiniIndex,
    MetadataFilter as MiniMF,
    MetadataFilters as MiniMFS,
    FilterOperator as MiniOp,
)

# 语料带 cat 与 year（年份刻意拉开，便于 GT 过滤）
CORPUS = [
    {"id": "d_harness", "cat": "线束", "year": 2026, "text": "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。"},
    {"id": "d_alum", "cat": "材料", "year": 2025, "text": "材料选型：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%。"},
    {"id": "d_bom", "cat": "BOM", "year": 2026, "text": "BOM 成本测算：整车 BOM 中电子电器占比提升到 35%。"},
    {"id": "d_quote", "cat": "报价", "year": 2024, "text": "供应商报价分析：报价差异常来自良率假设与年降条款。"},
    {"id": "d_pred", "cat": "预测", "year": 2026, "text": "成本预测：动力电池包的季度成本预测下调 8%，对应整车毛利改善。"},
    {"id": "d_logi", "cat": "物流", "year": 2025, "text": "包装物流：出口件改用可循环包装，单个零件包装成本下降 0.35 元。"},
]


def _real_build():
    lc.Settings.llm = ScriptedLLM(lambda p: "离线答案：过滤演示。")
    lc.Settings.embed_model = DeterministicEmbedding(16)
    docs = [RealDocument(text=x["text"], doc_id=x["id"], metadata={"cat": x["cat"], "year": x["year"]})
            for x in CORPUS]
    return lc.VectorStoreIndex.from_documents(docs, transformations=[RealSplitter(chunk_size=64, chunk_overlap=8)])


def _mini_build():
    MiniSettings.llm = ScriptedLLM(lambda p: "离线答案：过滤演示。")
    MiniSettings.embed_model = MockEmbedding(16)
    docs = [MiniDocument(text=x["text"], node_id=x["id"], metadata={"cat": x["cat"], "year": x["year"]})
            for x in CORPUS]
    return MiniIndex.from_documents(docs, transformations=[MiniSplitter(chunk_size=64, chunk_overlap=8)])


def _hit_ids(index, filters):
    retriever = index.as_retriever(similarity_top_k=10, filters=filters)
    return sorted(n.node.ref_doc_id for n in retriever.retrieve("成本影响"))


def main() -> None:
    section("1. 真实侧：四类过滤条件命中节点")
    real_idx = _real_build()
    r_eq = _hit_ids(real_idx, RealMFS(filters=[RealMF(key="cat", value="线束")], condition=RealCond.AND))
    r_gt = _hit_ids(real_idx, RealMFS(filters=[RealMF(key="year", value=2025, operator=RealOp.GT)], condition=RealCond.AND))
    r_or = _hit_ids(real_idx, RealMFS(filters=[RealMF(key="cat", value="线束"), RealMF(key="cat", value="材料")],
                                      condition=RealCond.OR))
    r_miss = _hit_ids(real_idx, RealMFS(filters=[RealMF(key="supplier", value="某供应商")], condition=RealCond.AND))
    kv("eq cat=线束", r_eq)
    kv("GT year>2025", r_gt)
    kv("OR cat=线束/材料", r_or)
    kv("eq 缺字段 supplier", r_miss)

    section("2. mini 侧：四类过滤条件命中节点")
    mini_idx = _mini_build()
    m_eq = _hit_ids(mini_idx, MiniMFS(filters=[MiniMF(key="cat", value="线束")], condition="and"))
    m_gt = _hit_ids(mini_idx, MiniMFS(filters=[MiniMF(key="year", value=2025, operator=MiniOp.GT)], condition="and"))
    m_or = _hit_ids(mini_idx, MiniMFS(filters=[MiniMF(key="cat", value="线束"), MiniMF(key="cat", value="材料")],
                                      condition="or"))
    m_miss = _hit_ids(mini_idx, MiniMFS(filters=[MiniMF(key="supplier", value="某供应商")], condition="and"))
    kv("eq cat=线束", m_eq)
    kv("GT year>2025", m_gt)
    kv("OR cat=线束/材料", m_or)
    kv("eq 缺字段 supplier", m_miss)

    section("3. excluded_llm_metadata_keys 语义（两侧同语义）")
    real_doc = RealDocument(text="正文", doc_id="x", metadata={"cat": "线束", "year": 2026},
                            excluded_llm_metadata_keys=["year"])
    mini_doc = MiniDocument(text="正文", node_id="x", metadata={"cat": "线束", "year": 2026},
                            excluded_llm_metadata_keys=["year"])
    kv("真实 LLM 模式含 year", "year" in real_doc.get_content(MetadataMode.LLM))
    kv("真实 ALL 模式含 year", "year" in real_doc.get_content(MetadataMode.ALL))
    kv("mini LLM 模式含 year", "year" in mini_doc.get_content("llm"))
    kv("mini ALL 模式含 year", "year" in mini_doc.get_content("all"))

    section("4. 对照小结")
    kv("断言1：eq 命中集合两侧一致", r_eq == m_eq)
    kv("断言2：GT 命中集合两侧一致", r_gt == m_gt)
    kv("断言3：OR 命中集合两侧一致", r_or == m_or)
    kv("断言4：缺字段 eq 两侧都为空", r_miss == m_miss == [])
    kv(
        "已知差异",
        "真实 FilterCondition 是枚举（.value 为 and/or/not），mini condition 直接用字符串；"
        "真实 FilterOperator 还含 any/all/text_match/contains/is_empty 等算子，mini 仅实现 eq/ne/gt/gte/lt/lte/in/nin/contains；"
        "缺字段时两侧都判 False（不命中），语义一致。",
    )


if __name__ == "__main__":
    main()
