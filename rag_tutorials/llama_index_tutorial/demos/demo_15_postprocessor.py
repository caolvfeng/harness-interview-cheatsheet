#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_15_postprocessor.py —— 第 15 章 检索后处理：阈值 / 关键词 / 窗口替换 / LLMRerank

对应章节：第 15 章（RAG 组成 9 · 节点后处理与重排序）
真实源码：
  llama_index/core/postprocessor/node.py（SimilarityPostprocessor / KeywordNodePostprocessor）
  llama_index/core/postprocessor/metadata_replacement.py（MetadataReplacementPostProcessor）
  llama_index/core/postprocessor/llm_rerank.py（LLMRerank）
mini 模块：mini_llamaindex/postprocessors.py（同名四件套 + apply_postprocessors）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_15_postprocessor.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, section, kv  # noqa: E402

from llama_index.core import Settings  # noqa: E402
from llama_index.core.schema import NodeWithScore, TextNode  # noqa: E402
from llama_index.core.postprocessor import (  # noqa: E402
    SimilarityPostprocessor,
    KeywordNodePostprocessor,
    MetadataReplacementPostProcessor,
    LLMRerank,
)

import mini_llamaindex as m  # noqa: E402

Q = "成本选型与包装物流"

# 同一批候选节点：(ref, 正文, 相似度, 窗口 metadata)；ref 存在 metadata["ref"] 作为稳定身份
RAW = [
    ("d_harness", "线束选型：铜价上涨 10%，低压线束单价上涨 4% 到 6%。", 0.72, "窗口：线束铜价与单价。"),
    ("d_alum", "材料选型：铝合金冲压件比钢板件轻 30% 左右。", 0.55, "窗口：铝合金轻量化收益。"),
    ("d_logi", "包装物流：出口件改用可循环包装，包装成本下降 0.35 元。", 0.42, "窗口：可循环包装成本。"),
    ("d_bom", "BOM 成本测算：电子电器占比提升到 35%。", 0.20, "窗口：BOM 结构占比。"),
]


def r_node(ref, text, score, window):
    return NodeWithScore(
        node=TextNode(node_id=ref, text=text, metadata={"window": window, "ref": ref}),
        score=score,
    )


def m_node(ref, text, score, window):
    return m.NodeWithScore(
        node=m.TextNode(node_id=ref, text=text, metadata={"window": window, "ref": ref}),
        score=score,
    )


def refs(nodes):
    return [n.node.metadata.get("ref") for n in nodes]


def previews(nodes):
    return [(n.node.metadata.get("ref"), n.node.text[:10]) for n in nodes]


def preview_map(nodes):
    return {n.node.metadata.get("ref"): n.node.text[:10] for n in nodes}


def main() -> None:
    section("1. 真实侧：阈值过滤 → 关键词排除 → 窗口替换")
    Settings.embed_model = DeterministicEmbedding(embed_dim=16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答")
    r_raw = [r_node(*row) for row in RAW]
    kv("原始候选出处", refs(r_raw))

    r_step1 = SimilarityPostprocessor(similarity_cutoff=0.35).postprocess_nodes(r_raw, query_str=Q)
    kv("阈值 0.35 后出处", refs(r_step1))

    try:
        r_kp = KeywordNodePostprocessor(exclude_keywords=["包装"])
        r_step2 = r_kp.postprocess_nodes(r_step1, query_str=Q)
        kv("关键词排除后出处", refs(r_step2))
    except Exception as e:  # noqa: BLE001 - 离线缺 spacy 时如实记录异常并降级
        kv("关键词后处理异常", f"{type(e).__name__}: {str(e)[:100]}")
        r_step2 = r_step1
        kv("关键词排除后出处（降级跳过）", refs(r_step2))

    r_step3 = MetadataReplacementPostProcessor("window").postprocess_nodes(r_step2, query_str=Q)
    kv("窗口替换后 (ref, 正文[:10])", previews(r_step3))

    section("2. mini 侧：阈值过滤 → 关键词排除 → 窗口替换")
    m.Settings.embed_model = m.MockEmbedding(embed_dim=16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答")
    m_raw = [m_node(*row) for row in RAW]
    kv("原始候选出处", refs(m_raw))

    m_step1 = m.SimilarityPostprocessor(similarity_cutoff=0.35).postprocess_nodes(m_raw)
    kv("阈值 0.35 后出处", refs(m_step1))

    m_step2 = m.KeywordNodePostprocessor(exclude_keywords=["包装"]).postprocess_nodes(m_step1)
    kv("关键词排除后出处", refs(m_step2))

    m_step3 = m.MetadataReplacementPostProcessor("window").postprocess_nodes(m_step2)
    kv("窗口替换后 (ref, 正文[:10])", previews(m_step3))

    section("3. LLMRerank：脚本化重排翻转顺序（两侧各取全新前 3 候选）")
    r_rerank_raw = [r_node(*row) for row in RAW[:3]]
    r_llm = ScriptedLLM(lambda _p: "answer_num: 2, answer_relevance: 0.9\nanswer_num: 1, answer_relevance: 0.7")
    r_rerank = LLMRerank(llm=r_llm, top_n=2)
    r_before = [n.node.text[:10] for n in r_rerank_raw]
    r_after = refs(r_rerank.postprocess_nodes(r_rerank_raw, query_str=Q))
    kv("重排前顺序", r_before)
    kv("重排后出处", r_after)

    m_rerank_raw = [m_node(*row) for row in RAW[:3]]
    m_llm = m.ScriptedLLM(lambda _p: "2\n1")
    m_rerank = m.LLMRerank(m_llm, top_n=2)
    m_before = [n.node.text[:10] for n in m_rerank_raw]
    m_after = refs(m_rerank.postprocess_nodes(m_rerank_raw))
    kv("重排前顺序", m_before)
    kv("重排后出处", m_after)

    section("4. 对照小结")
    kv("一致性 阈值过滤后出处 real=mini", refs(r_step1) == refs(m_step1))
    common = [x[0] for x in RAW if x[0] in ("d_harness", "d_alum")]
    r_map, m_map = preview_map(r_step3), preview_map(m_step3)
    kv("一致性 窗口替换后公共节点正文 real=mini", all(r_map[k] == m_map[k] for k in common))
    kv("一致性 Rerank 后顺序 real=mini", r_after == m_after == ["d_alum", "d_harness"])
    kv("已知差异", "真实 SentenceWindowNodeParser 离线依赖 nltk 分句、不按中文「。」切分（整段归为 1 节点），"
                 "故本案例两侧均用显式构造的候选节点直接演示后处理链；"
                 "真实 KeywordNodePostprocessor 依赖 spacy（未安装时抛 ImportError，本案例降级跳过），"
                 "mini 用子串匹配做关键词排除；真实 LLMRerank 解析 `answer_num: n, answer_relevance: f` 行格式，"
                 "mini 正则解析裸数字；真实窗口替换原地 set_content，mini 新建 TextNode")


if __name__ == "__main__":
    main()
