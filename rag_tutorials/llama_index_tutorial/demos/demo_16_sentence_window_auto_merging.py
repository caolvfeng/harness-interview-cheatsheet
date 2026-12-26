#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_16_sentence_window_auto_merging.py —— 第 16 章 句子窗口解析器与自动合并检索器

对应章节：第 16 章（RAG 组成 8 · 节点解析与层级检索）
真实源码：
  - llama-index-core/llama_index/core/node_parser/text/sentence_window.py（SentenceWindowNodeParser）
  - llama-index-core/llama_index/core/node_parser/relational/hierarchical.py（HierarchicalNodeParser / get_leaf_nodes）
  - llama-index-core/llama_index/core/retrievers/auto_merging_retriever.py（AutoMergingRetriever）
mini 模块：mini_llamaindex/splitters.py、mini_llamaindex/retrievers.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_16_sentence_window_auto_merging.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import COST_CORPUS, DeterministicEmbedding, fresh_dir, kv, section  # noqa: E402

# 真实侧（0.14.27，离线）
from llama_index.core import VectorStoreIndex  # noqa: E402
from llama_index.core.node_parser import HierarchicalNodeParser, SentenceWindowNodeParser  # noqa: E402
from llama_index.core.node_parser.relational.hierarchical import get_leaf_nodes  # noqa: E402
from llama_index.core.retrievers import AutoMergingRetriever  # noqa: E402
from llama_index.core.schema import Document, NodeRelationship  # noqa: E402

# mini 侧
import mini_llamaindex as mi  # noqa: E402


def real_docs() -> list[Document]:
    return [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def mini_docs() -> list[mi.Document]:
    return [mi.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]}) for x in COST_CORPUS]


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


@contextlib.contextmanager
def silence_stdout():
    """屏蔽真实侧切块器在小 chunk_size 下打到 stdout 的提示语（确定性教学快照只留本案例输出）。"""
    saved = sys.stdout
    sys.stdout = io.StringIO()
    try:
        yield
    finally:
        sys.stdout = saved


def main() -> None:
    fresh_dir("demo_16")
    results: list[bool] = []

    # ── 1. SentenceWindowNodeParser：单句节点 + 窗口 metadata ──────────────────
    section("1. SentenceWindowNodeParser（window_size=1）")

    sw_real = SentenceWindowNodeParser(window_size=1)
    real_nodes = sw_real.get_nodes_from_documents(real_docs())
    n0 = real_nodes[0]
    kv("真实侧 节点数", len(real_nodes))
    kv("真实侧 node0 正文", repr(n0.text))
    kv("真实侧 node0 metadata 键", sorted(n0.metadata.keys()))
    kv("真实侧 node0 window", repr(n0.metadata.get("window")))
    kv("真实侧 node0 original_text", repr(n0.metadata.get("original_text")))

    sw_mini = mi.SentenceWindowNodeParser(window_size=1)
    mini_nodes = sw_mini.get_nodes_from_documents(mini_docs())
    m0 = mini_nodes[0]
    kv("mini 侧 节点数", len(mini_nodes))
    kv("mini 侧 node0 正文", repr(m0.text))
    kv("mini 侧 node0 metadata 键", sorted(m0.metadata.keys()))
    kv("mini 侧 node0 window", repr(m0.metadata.get("window")))
    kv("mini 侧 node0 original_text", repr(m0.metadata.get("original_text")))

    results.append(check("metadata 键集合一致",
                         sorted(n0.metadata.keys()), sorted(m0.metadata.keys())))
    results.append(check("original_text == 正文",
                         n0.metadata.get("original_text") == n0.text,
                         m0.metadata.get("original_text") == m0.text))

    # ── 2. HierarchicalNodeParser：父子层级 + 叶子节点 ─────────────────────────
    section("2. HierarchicalNodeParser（chunk_sizes=[64, 24]）")

    hp_real = HierarchicalNodeParser.from_defaults(chunk_sizes=[64, 24])
    with silence_stdout():
        real_hnodes = hp_real.get_nodes_from_documents(real_docs())
    real_leaves = get_leaf_nodes(real_hnodes)
    real_parents = [n for n in real_hnodes if n.relationships.get(NodeRelationship.CHILD)]
    kv("真实侧 总节点 / 父节点 / 叶子", f"{len(real_hnodes)} / {len(real_parents)} / {len(real_leaves)}")
    kv("真实侧 首个父节点子节点数", len(real_parents[0].child_nodes))

    hp_mini = mi.HierarchicalNodeParser(chunk_sizes=[64, 24])
    mini_hnodes = hp_mini.get_nodes_from_documents(mini_docs())
    mini_leaves = mi.get_leaf_nodes(mini_hnodes)
    mini_parents = [n for n in mini_hnodes if n.relationships.get(mi.NodeRelationship.CHILD)]
    kv("mini 侧 总节点 / 父节点 / 叶子", f"{len(mini_hnodes)} / {len(mini_parents)} / {len(mini_leaves)}")
    kv("mini 侧 首个父节点子节点数", len(mini_parents[0].child_nodes))

    results.append(check("父节点数量一致", len(real_parents), len(mini_parents)))
    results.append(check("每个父节点都挂有子节点",
                         all(len(p.child_nodes) >= 1 for p in real_parents),
                         all(len(p.child_nodes) >= 1 for p in mini_parents)))

    # ── 3. AutoMergingRetriever：叶子命中足够比例后回退到父节点 ─────────────────
    section("3. AutoMergingRetriever（simple_ratio_thresh=0.5）")

    with silence_stdout():
        idx_real = VectorStoreIndex.from_documents(
            real_docs(), transformations=[hp_real], embed_model=DeterministicEmbedding(16))
    base_real = idx_real.as_retriever(similarity_top_k=4)
    real_children = base_real.retrieve("线束 铜价 单价 上涨")
    amr_real = AutoMergingRetriever(base_real, idx_real.storage_context, simple_ratio_thresh=0.5)
    real_merged = amr_real.retrieve("线束 铜价 单价 上涨")
    real_has_parent = any(n.relationships.get(NodeRelationship.CHILD) for n in (x.node for x in real_merged))
    kv("真实侧 子节点命中数", len(real_children))
    kv("真实侧 合并后返回节点数", len(real_merged))
    kv("真实侧 是否合并出父节点", real_has_parent)
    kv("真实侧 暴露 last_merges 属性", hasattr(amr_real, "last_merges"))

    idx_mini = mi.VectorStoreIndex.from_documents(
        mini_docs(), transformations=[hp_mini], embed_model=mi.MockEmbedding(16))
    base_mini = idx_mini.as_retriever(similarity_top_k=4)
    mini_children = base_mini.retrieve("线束 铜价 单价 上涨")
    amr_mini = mi.AutoMergingRetriever(base_mini, idx_mini.storage_context, simple_ratio_thresh=0.5)
    mini_merged = amr_mini.retrieve("线束 铜价 单价 上涨")
    mini_has_parent = any(mi.NodeRelationship.CHILD in n.node.relationships for n in mini_merged)
    kv("mini 侧 子节点命中数", len(mini_children))
    kv("mini 侧 合并后返回节点数", len(mini_merged))
    kv("mini 侧 是否合并出父节点", mini_has_parent)
    kv("mini 侧 last_merges", amr_mini.last_merges)

    results.append(check("底层检索器子节点命中数一致", len(real_children), len(mini_children)))
    results.append(check("两侧都发生了父节点合并", real_has_parent, mini_has_parent))

    # ── 4. 对照小结 ───────────────────────────────────────────────────────────
    section("4. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "真实侧 AutoMergingRetriever 沿层级递归向上合并，并按子节点均分回填父节点分数；"
                      "mini 只合并一层，父节点分数置 None，且通过 last_merges 记录合并明细。")
    kv("已知差异 2", "句子窗口/层级解析的分句与切块算法不同，两侧节点总数、叶子数会有差异；"
                      "教学中只比较键集合、父子结构与合并决策这类契约字段。")


if __name__ == "__main__":
    main()
