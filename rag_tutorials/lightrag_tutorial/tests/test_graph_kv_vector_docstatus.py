#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_graph_kv_vector_docstatus.py —— 覆盖图 / KV / 向量 / 文档状态四类存储的读写与口径。

口径：
- ``GraphStorage`` 节点 / 边、邻居、度数、社区标签确定性、stats；
- ``KVStorage`` 画像 upsert/get/all/keys；``LLMCache`` 命中 / 未命中记账；
- ``VectorStorage`` 三类分桶、阈值过滤、top_k 截断、删除；
- ``DocStatusStorage`` 状态读写、按状态列表、summary 与 NotFoundError 文案。

全部离线，仅用 unittest 标准库。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from mini_lightrag import (  # noqa: E402
    CACHE_KIND_CHUNK,
    CACHE_KIND_ENTITY,
    CACHE_KIND_RELATION,
    DocStatus,
    DocStatusStorage,
    EntityNode,
    GraphStorage,
    KVStorage,
    KIND_CHUNK,
    KIND_ENTITY,
    KIND_RELATION,
    LLMCache,
    Relation,
    VECTOR_KINDS,
    VectorStorage,
    community_label,
    list_statuses,
    prompt_hash,
)
from mini_lightrag.errors import NotFoundError, ValidationError  # noqa: E402


def _rel(src: str, tgt: str, source_id: str = "chk-0001") -> Relation:
    return Relation(src=src, tgt=tgt, description=f"{src} 关联 {tgt}", keywords=["kw"],
                    weight=1.0, source_id=source_id)


class TestCommunityLabel(unittest.TestCase):
    """社区标签确定性分桶。"""

    def test_label_format_and_range(self) -> None:
        label = community_label("星舟物流")
        self.assertRegex(label, r"^c-\d{2}$")
        self.assertIn(int(label.split("-")[1]), range(16))

    def test_label_deterministic(self) -> None:
        self.assertEqual(community_label("星舟物流"), community_label("星舟物流"))


class TestGraphStorage(unittest.TestCase):
    """图存储读写与遍历。"""

    def setUp(self) -> None:
        self.graph = GraphStorage()
        self.graph.upsert_node(EntityNode(name="星舟物流", type="organization", description="物流企业", source_id="c1"))
        self.graph.upsert_node(EntityNode(name="华南冷链专线", type="route", description="线路", source_id="c2"))
        self.graph.upsert_edge(_rel("星舟物流", "华南冷链专线"))
        self.graph.upsert_edge(_rel("华南冷链专线", "冷藏车厢", source_id="c2"))
        self.graph.upsert_node(EntityNode(name="冷藏车厢", type="equipment", description="车厢", source_id="c2"))

    def test_get_node_found_and_missing(self) -> None:
        self.assertEqual(self.graph.get_node("星舟物流").name, "星舟物流")
        self.assertIsNone(self.graph.get_node("不存在实体"))

    def test_get_edge_found_and_missing(self) -> None:
        edge = self.graph.get_edge("星舟物流", "华南冷链专线")
        self.assertIsNotNone(edge)
        self.assertIsNone(self.graph.get_edge("星舟物流", "冷藏车厢"))

    def test_neighbors_one_hop(self) -> None:
        neigh = self.graph.neighbors("华南冷链专线", k=1)
        self.assertEqual(neigh, ["冷藏车厢", "星舟物流"])
        # k=2 在 mini 固定一跳；k<1 返回空。
        self.assertEqual(self.graph.neighbors("星舟物流", k=2), ["华南冷链专线"])
        self.assertEqual(self.graph.neighbors("星舟物流", k=0), [])

    def test_edge_degrees(self) -> None:
        degrees = self.graph.edge_degrees()
        self.assertEqual(degrees["华南冷链专线"], 2)
        self.assertEqual(degrees["星舟物流"], 1)

    def test_stats_counts(self) -> None:
        stats = self.graph.stats()
        self.assertEqual(stats["nodes"], 3)
        self.assertEqual(stats["edges"], 2)
        self.assertEqual(stats["described_nodes"], 3)

    def test_upsert_node_keeps_longer_description(self) -> None:
        self.graph.upsert_node(EntityNode(name="星舟物流", description="更短", source_id="c1"))
        self.assertEqual(self.graph.get_node("星舟物流").description, "物流企业")

    def test_delete_node_removes_edges(self) -> None:
        self.graph.delete_node("华南冷链专线")
        self.assertIsNone(self.graph.get_node("华南冷链专线"))
        self.assertEqual(len(self.graph.edges), 0)

    def test_delete_edge(self) -> None:
        self.graph.delete_edge("星舟物流", "华南冷链专线")
        self.assertIsNone(self.graph.get_edge("星舟物流", "华南冷链专线"))

    def test_remove_source_edges(self) -> None:
        removed = self.graph.remove_source_edges("c2")
        self.assertEqual(removed, sorted(removed))
        self.assertEqual(len(removed), 1)


class TestKVStorage(unittest.TestCase):
    """通用画像 KV 读写。"""

    def setUp(self) -> None:
        self.kv = KVStorage(CACHE_KIND_ENTITY)
        self.kv.upsert(["a", "b"], [{"name": "A", "source_id": "c1"}, {"name": "B"}])

    def test_found_and_missing(self) -> None:
        self.assertEqual(self.kv.get("a")["name"], "A")
        self.assertIsNone(self.kv.get("zz"))

    def test_all_and_keys_sorted(self) -> None:
        self.assertEqual(list(self.kv.all().keys()), ["a", "b"])
        self.assertEqual(self.kv.keys(), ["a", "b"])

    def test_upsert_merges_fields(self) -> None:
        self.kv.upsert(["a"], [{"degree": 3}])
        self.assertEqual(self.kv.get("a")["degree"], 3)
        self.assertEqual(self.kv.get("a")["name"], "A")

    def test_delete_and_count(self) -> None:
        self.assertEqual(self.kv.count(), 2)
        self.kv.delete("a")
        self.assertEqual(self.kv.keys(), ["b"])
        self.assertEqual(self.kv.count(), 1)

    def test_referenced_by(self) -> None:
        self.assertTrue(self.kv.referenced_by("a"))
        self.assertFalse(self.kv.referenced_by("b"))

    def test_length_mismatch_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            self.kv.upsert(["x"], [{"v": 1}, {"v": 2}])

    def test_kind_constants(self) -> None:
        self.assertEqual((CACHE_KIND_ENTITY, CACHE_KIND_RELATION, CACHE_KIND_CHUNK),
                         ("entity", "relation", "chunk"))


class TestLLMCache(unittest.TestCase):
    """Prompt 哈希缓存命中记账。"""

    def test_miss_then_hit(self) -> None:
        cache = LLMCache()
        self.assertIsNone(cache.get("同一个 prompt"))
        cache.put("同一个 prompt", "响应")
        cache.put("p2", "r2")
        self.assertEqual(cache.get("同一个 prompt"), "响应")
        self.assertEqual((cache.hits, cache.misses), (1, 1))
        self.assertEqual(cache.size(), 2)

    def test_snapshot(self) -> None:
        cache = LLMCache()
        cache.get("p")
        snapshot = cache.snapshot()
        self.assertEqual(snapshot, {"hits": 0, "misses": 1, "size": 0})

    def test_prompt_hash_deterministic(self) -> None:
        self.assertEqual(prompt_hash("文本"), prompt_hash("文本"))
        self.assertEqual(len(prompt_hash("文本")), 64)


class TestVectorStorage(unittest.TestCase):
    """向量分桶、阈值、截断与删除。"""

    def setUp(self) -> None:
        self.vec = VectorStorage()
        self.vec.upsert("c1", "冷链专线 温控", KIND_CHUNK, {"doc_id": "doc-a"})
        self.vec.upsert("e1", "冷链专线", KIND_ENTITY)
        self.vec.upsert("r1", "星舟物流 开通 专线", KIND_RELATION)

    def test_three_kinds_buckets(self) -> None:
        self.assertEqual(VECTOR_KINDS, [KIND_CHUNK, KIND_ENTITY, KIND_RELATION])
        self.assertEqual(self.vec.stats(), {"chunk": 1, "entity": 1, "relation": 1})

    def test_query_kind_filter(self) -> None:
        hits = self.vec.query("冷链专线", kind=KIND_CHUNK)
        self.assertEqual([h["kind"] for h in hits], [KIND_CHUNK])

    def test_threshold_filters(self) -> None:
        hits = self.vec.query("冷链专线", threshold=0.9)
        self.assertGreaterEqual(len(hits), 1)
        self.assertGreaterEqual(hits[0]["score"], 0.9)

    def test_top_k_truncation_and_zero(self) -> None:
        hits = self.vec.query("星舟物流 冷链", top_k=1)
        self.assertEqual(len(hits), 1)
        self.assertEqual(self.vec.query("任意文本", top_k=0), [])

    def test_delete_cross_bucket(self) -> None:
        removed = self.vec.delete(["c1", "e1", "r1"])
        self.assertEqual(removed, 3)
        self.assertEqual(self.vec.count(), 0)

    def test_delete_by_doc(self) -> None:
        removed = self.vec.delete_by_doc("doc-a")
        self.assertEqual(removed, ["c1"])

    def test_count_by_kind(self) -> None:
        self.assertEqual(self.vec.count(KIND_ENTITY), 1)
        self.assertEqual(self.vec.count(), 3)

    def test_unknown_kind_rejected(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            self.vec.upsert("x", "文本", "image")
        self.assertEqual(str(ctx.exception), "unknown vector kind: image")

    def test_query_record_payload(self) -> None:
        hits = self.vec.query("冷链专线", kind=KIND_CHUNK)
        self.assertEqual(hits[0]["payload"]["doc_id"], "doc-a")


class TestDocStatusStorage(unittest.TestCase):
    """文档状态表读写与 NotFoundError 文案。"""

    def setUp(self) -> None:
        self.store = DocStatusStorage()
        self.store.set_status("doc-a", DocStatus.PROCESSING)
        self.store.set_status("doc-b", DocStatus.PROCESSED)
        self.store.set_status("doc-c", DocStatus.FAILED, error="坏 JSON")

    def test_get_status(self) -> None:
        record = self.store.get_status("doc-b")
        self.assertEqual(record["status"], "processed")

    def test_get_missing_raises_fixed_message(self) -> None:
        with self.assertRaises(NotFoundError) as ctx:
            self.store.get_status("doc-nope")
        self.assertEqual(str(ctx.exception), "document not found: doc-nope")

    def test_list_by_status(self) -> None:
        self.assertEqual(self.store.list_by_status(DocStatus.PROCESSED), ["doc-b"])
        self.assertEqual(self.store.list_by_status(DocStatus.FAILED), ["doc-c"])

    def test_summary_counts(self) -> None:
        summary = self.store.summary()
        self.assertEqual(summary, {"failed": 1, "pending": 0, "processed": 1, "processing": 1})
        self.assertEqual(self.store.count(), 3)
        self.assertEqual(list_statuses(), ["failed", "pending", "processed", "processing"])

    def test_delete_record(self) -> None:
        self.store.delete("doc-a")
        self.assertEqual(self.store.count(), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
