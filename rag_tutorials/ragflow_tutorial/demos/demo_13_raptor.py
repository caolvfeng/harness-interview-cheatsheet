# -*- coding: utf-8 -*-
"""第 13 章 RAPTOR 与层级摘要：SummaryTree 层级构建、levels/stats、检索命中与源 chunk 回溯。

演示 ``SummaryTree.build(chunks, cluster_size=3)`` 把相邻分块逐层聚合成父节点；
``levels`` 记录每层节点，``stats`` 给层级数与节点数；``search`` 返回
level/node/sources，高层节点的 sources 可回溯到最底层源 chunk id。

真实锚点：internal/ingestion/component/chunker/hierarchy.go: buildTree（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import SummaryTree  # noqa: E402


def main() -> None:
    fx = S.build_fixture()
    tree = SummaryTree().build(fx.chunks, cluster_size=3)

    # ── 1. 层级结构与统计 ───────────────────────────────────────────────
    print(S.section("层级结构 levels"))
    for level_idx, level in enumerate(tree.levels):
        nodes = [{"node": node["id"], "sources": node["sources"],
                  "summary": node["summary"][:24]} for node in level]
        print(S.kv(f"level_{level_idx}", nodes))

    print(S.section("tree.stats()"))
    print(S.kv("stats", tree.stats()))

    # ── 2. 检索命中：level / node / sources ─────────────────────────────
    print(S.section("search 命中"))
    hits = tree.search("铜价 线束 报价", top_k=5)
    for hit in hits:
        print(S.kv(hit["node"], {"level": hit["level"], "sources": hit["sources"]}))

    # ── 3. 回溯：所有 sources 都是合法源 chunk id，叶子节点 sources == 自身 ─
    print(S.section("源 chunk 回溯核对"))
    chunk_ids = {c.id for c in fx.chunks}
    all_sources = sorted({src for level in tree.levels for node in level for src in node["sources"]})
    print(S.kv("sources", all_sources))
    print(S.kv("sources_subset_of_chunks", set(all_sources).issubset(chunk_ids)))

    leaf_match = all(node["sources"] == [node["id"]] for node in tree.levels[0])
    print(S.kv("leaf_sources_self", leaf_match))

    root = tree.levels[-1][0]
    print(S.kv("root_node", root["id"]))
    print(S.kv("root_covers_all", sorted(root["sources"]) == sorted(chunk_ids)))

    # ── 4. 聚类簇大小对照：cluster_size=4 的层级更扁平 ──────────────────
    print(S.section("cluster_size 对照"))
    wide = SummaryTree().build(fx.chunks, cluster_size=4)
    print(S.kv("cluster_size_3", tree.stats()))
    print(S.kv("cluster_size_4", wide.stats()))
    print(S.kv("wide_levels", [len(level) for level in wide.levels]))


if __name__ == "__main__":
    main()
