#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_02_schema_nodes.py —— 第 2 章 数据基元：Document / Node / 血缘关系

对应章节：第 2 章（Document / TextNode / NodeRelationship / NodeWithScore）
真实源码：llama-index-core/llama_index/core/schema.py（BaseNode / TextNode / Document / NodeWithScore）
mini 模块：mini_llamaindex/schema.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_02_schema_nodes.py
"""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv  # noqa: E402

from llama_index.core.schema import (  # noqa: E402
    Document as RealDocument,
    TextNode as RealTextNode,
    NodeRelationship as RealRel,
    RelatedNodeInfo as RealRelInfo,
    NodeWithScore as RealNWS,
    MetadataMode,
)

from mini_llamaindex import (  # noqa: E402
    Document as MiniDocument,
    TextNode as MiniTextNode,
    NodeRelationship as MiniRel,
    RelatedNodeInfo as MiniRelInfo,
    NodeWithScore as MiniNWS,
)


def real_side() -> dict:
    section("1. 真实侧：Document 与 get_content 四种模式")
    doc = RealDocument(
        text="线束单价随铜价上涨",
        doc_id="d1",
        metadata={"cat": "线束", "year": 2026},
        excluded_embed_metadata_keys=["year"],
        excluded_llm_metadata_keys=["year"],
    )
    kv("doc.doc_id", doc.doc_id)
    kv("hash 长度", len(doc.hash))
    kv("hash 前 12 位", doc.hash[:12])
    for mode in (MetadataMode.ALL, MetadataMode.EMBED, MetadataMode.LLM, MetadataMode.NONE):
        kv(f"get_content({mode.value})", repr(doc.get_content(mode)))

    node = RealTextNode(text="子节点正文", metadata={"cat": "线束"})
    kv("TextNode 默认 node_id 长度", len(node.node_id))
    kv("TextNode 默认 node_id 含连字符", "-" in node.node_id)
    kv("TextNode hash 长度", len(node.hash))
    node.relationships[RealRel.SOURCE] = RealRelInfo(node_id="d1", metadata={"cat": "线束"})
    node.relationships[RealRel.PREVIOUS] = RealRelInfo(node_id="prev-1")
    node.relationships[RealRel.NEXT] = RealRelInfo(node_id="next-1")
    kv("ref_doc_id", node.ref_doc_id)
    kv("prev_node.node_id", node.prev_node.node_id)
    kv("next_node.node_id", node.next_node.node_id)
    rel = node.as_related_node_info().to_dict()
    kv("related_node_info 键", sorted(rel.keys()))
    kv("related.node_id", rel["node_id"])
    nws = RealNWS(node=node, score=0.7123)
    kv("NodeWithScore.score", nws.score)
    kv("NodeWithScore.node.node_id", nws.node.node_id)
    return {
        "ref_doc_id": node.ref_doc_id,
        "prev": node.prev_node.node_id,
        "next": node.next_node.node_id,
        "score": nws.score,
        "none_text": doc.get_content(MetadataMode.NONE),
        "embed_has_year": "year" in doc.get_content(MetadataMode.EMBED),
        "llm_has_year": "year" in doc.get_content(MetadataMode.LLM),
        "all_has_year": "year" in doc.get_content(MetadataMode.ALL),
    }


def mini_side() -> dict:
    section("2. mini 侧：Document 与 get_content 四种模式")
    doc = MiniDocument(
        text="线束单价随铜价上涨",
        node_id="d1",
        metadata={"cat": "线束", "year": 2026},
        excluded_embed_metadata_keys=["year"],
        excluded_llm_metadata_keys=["year"],
    )
    kv("doc.node_id", doc.node_id)
    kv("hash 长度", len(doc.hash()))
    kv("hash 前 12 位", doc.hash()[:12])
    for mode in ("all", "embed", "llm", "none"):
        kv(f"get_content({mode})", repr(doc.get_content(mode)))

    node = MiniTextNode(text="子节点正文", metadata={"cat": "线束"})
    kv("TextNode 默认 node_id 长度", len(node.node_id))
    kv("TextNode 默认 node_id 含连字符", "-" in node.node_id)
    kv("TextNode hash 长度", len(node.hash()))
    node.relationships[MiniRel.SOURCE] = MiniRelInfo(node_id="d1", metadata={"cat": "线束"})
    node.relationships[MiniRel.PREVIOUS] = MiniRelInfo(node_id="prev-1")
    node.relationships[MiniRel.NEXT] = MiniRelInfo(node_id="next-1")
    kv("ref_doc_id", node.ref_doc_id)
    kv("prev_node.node_id", node.prev_node.node_id)
    kv("next_node.node_id", node.next_node.node_id)
    rel = asdict(node.as_related_node_info())
    kv("related_node_info 键", sorted(rel.keys()))
    kv("related.node_id", rel["node_id"])
    nws = MiniNWS(node=node, score=0.7123)
    kv("NodeWithScore.score", nws.score)
    kv("NodeWithScore.node.node_id", nws.node.node_id)
    return {
        "ref_doc_id": node.ref_doc_id,
        "prev": node.prev_node.node_id,
        "next": node.next_node.node_id,
        "score": nws.score,
        "none_text": doc.get_content("none"),
        "embed_has_year": "year" in doc.get_content("embed"),
        "llm_has_year": "year" in doc.get_content("llm"),
        "all_has_year": "year" in doc.get_content("all"),
    }


def main() -> None:
    real = real_side()
    mini = mini_side()

    section("3. 对照小结")
    same_ref = real["ref_doc_id"] == mini["ref_doc_id"] == "d1"
    same_prev_next = real["prev"] == mini["prev"] == "prev-1" and real["next"] == mini["next"] == "next-1"
    same_score = abs(real["score"] - mini["score"]) < 1e-9
    same_none = real["none_text"] == mini["none_text"]
    same_exclude = (real["embed_has_year"] is False and real["llm_has_year"] is False
                    and real["all_has_year"] is True
                    and mini["embed_has_year"] is False and mini["llm_has_year"] is False
                    and mini["all_has_year"] is True)
    kv("断言1：SOURCE 血缘 ref_doc_id 两侧一致", same_ref)
    kv("断言2：PREVIOUS/NEXT 邻居 node_id 两侧一致", same_prev_next)
    kv("断言3：NodeWithScore.score 两侧一致", same_score)
    kv("断言4：NONE 模式正文两侧一致", same_none)
    kv("断言5：excluded 键在 embed/llm 剔除、all 保留（两侧同语义）", same_exclude)
    kv(
        "已知差异",
        "真实 hash 为 sha256（64 位 hex，含 metadata 参与），mini hash 为 md5(text)（32 位 hex）；"
        "真实 metadata 拼接用换行符、mini 用 ', '；真实 RelatedNodeInfo.node_type 经枚举序列化，"
        "mini 直接存字符串，故 content 串与 hash 不做逐字相等断言。",
    )


if __name__ == "__main__":
    main()
