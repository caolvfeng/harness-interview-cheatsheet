# -*- coding: utf-8 -*-
"""tests/test_04_stores_indices.py

覆盖 RAG 组成：
  - 组成 4 文档/索引存储：SimpleKVStore、SimpleDocumentStore（docs / ref_doc_info）、
    SimpleIndexStore.index_structs()、StorageContext.from_defaults/persist/from_persist_dir 往返
  - 组成 5 向量存储：SimpleVectorStore、MetadataFilters 各 FilterOperator（缺字段、AND/OR、
    IN、CONTAINS、GT/GTE/LT/LTE）
  - 组成 4 索引层：VectorStoreIndex.from_documents/(nodes)/insert/insert_nodes/delete_ref_doc/
    refresh_ref_doc、SummaryIndex、KeywordTableIndex、IndexDict

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - storage/kvstore/simple_kvstore.py / storage/docstore/simple_docstore.py /
    storage/index_store/simple_index_store.py / vector_stores/simple.py /
    storage/storage_context.py
  - vector_stores/types.py（MetadataFilter(s) / FilterOperator）
  - indices/vector_store/base.py / indices/list/base.py / indices/keyword_table/base.py

对应 mini 模块：``mini_llamaindex.stores`` / ``mini_llamaindex.indices``。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    Document,
    NodeRelationship,
    RelatedNodeInfo,
    FilterOperator,
    IndexDict,
    KeywordTableIndex,
    MetadataFilter,
    MetadataFilters,
    MockEmbedding,
    SimpleDocumentStore,
    SimpleIndexStore,
    SimpleKVStore,
    SimpleVectorStore,
    StorageContext,
    SummaryIndex,
    TextNode,
    VectorStoreIndex,
)


def _nodes_with_metadata() -> list[TextNode]:
    return [
        TextNode(text="铜价上浮带动低压线束单价上涨。", node_id="n1",
                 metadata={"cat": "线束", "price": 120, "region": "华南"}),
        TextNode(text="铝合金冲压件轻量化方案。", node_id="n2",
                 metadata={"cat": "材料", "price": 80, "region": "华东"}),
        TextNode(text="供应商报价比对与年降条款。", node_id="n3",
                 metadata={"cat": "采购", "price": 95, "region": "华南"}),
        TextNode(text="电子电器成本占比测算。", node_id="n4",
                 metadata={"cat": "电子", "price": 200, "region": "华北"}),
    ]


# ───────────────────────────── 组成 4 · SimpleKVStore ─────────────────────────────


class TestSimpleKVStore(unittest.TestCase):

    def test_put_get_and_missing(self):
        store = SimpleKVStore()
        self.assertIsNone(store.get("k"))
        store.put("k", {"a": 1})
        self.assertEqual(store.get("k"), {"a": 1})

    def test_get_all_returns_copy(self):
        store = SimpleKVStore(data={"k": 1})
        all_data = store.get_all()
        all_data["junk"] = 2
        self.assertNotIn("junk", store.get_all())

    def test_delete_missing_is_noop(self):
        store = SimpleKVStore()
        store.delete("absent")
        self.assertIsNone(store.get("absent"))

    def test_to_from_dict_roundtrip(self):
        store = SimpleKVStore(data={"k": {"v": [1, 2]}})
        restored = SimpleKVStore.from_dict(store.to_dict())
        self.assertEqual(restored.get("k"), {"v": [1, 2]})

    def test_persist_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kv.json"
            SimpleKVStore(data={"k": "值"}).persist(path)
            restored = SimpleKVStore.from_persist_path(path)
            self.assertEqual(restored.get("k"), "值")

    def test_from_persist_missing_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SimpleKVStore.from_persist_path(Path(tmp) / "absent.json")
            self.assertEqual(store.get_all(), {})


# ───────────────────────────── 组成 4 · SimpleDocumentStore ─────────────────────────────


class TestSimpleDocumentStore(unittest.TestCase):

    def test_add_and_get_node(self):
        store = SimpleDocumentStore()
        nodes = _nodes_with_metadata()
        store.add_documents(nodes)
        self.assertEqual(store.get_node("n1").text, nodes[0].text)
        self.assertIsNone(store.get_node("absent"))

    def test_ref_doc_info_groups_nodes(self):
        store = SimpleDocumentStore()
        doc = Document(text="母文档", node_id="doc-x")
        child = TextNode(text="子节点", node_id="c1")
        child.relationships[NodeRelationship.SOURCE] = RelatedNodeInfo(node_id=doc.node_id)
        store.add_documents([child])
        self.assertEqual(store.ref_doc_info["doc-x"], {"c1"})
        self.assertTrue(store.document_exists("doc-x"))
        self.assertTrue(store.document_exists("c1"))

    def test_duplicate_add_without_allow_update_skips(self):
        store = SimpleDocumentStore()
        nodes = _nodes_with_metadata()
        store.add_documents(nodes)
        original = store.get_node("n1").text
        dup = TextNode(text="被覆盖的新文本", node_id="n1")
        store.add_documents([dup])
        self.assertEqual(store.get_node("n1").text, original)

    def test_allow_update_replaces(self):
        store = SimpleDocumentStore()
        store.add_documents(_nodes_with_metadata())
        store.add_documents([TextNode(text="更新文本", node_id="n1")], allow_update=True)
        self.assertEqual(store.get_node("n1").text, "更新文本")

    def test_delete_document_by_ref_doc(self):
        store = SimpleDocumentStore()
        doc = Document(text="母文档", node_id="doc-x")
        child = TextNode(text="子节点", node_id="c1")
        child.relationships[NodeRelationship.SOURCE] = RelatedNodeInfo(node_id=doc.node_id)
        store.add_documents([child])
        store.delete_document("doc-x")
        self.assertIsNone(store.get_node("c1"))
        self.assertNotIn("doc-x", store.ref_doc_info)

    def test_delete_document_missing_raises(self):
        store = SimpleDocumentStore()
        with self.assertRaises(KeyError):
            store.delete_document("absent", raise_error=True)
        # raise_error=False 静默
        store.delete_document("absent", raise_error=False)

    def test_to_from_dict_roundtrip(self):
        store = SimpleDocumentStore()
        store.add_documents(_nodes_with_metadata())
        restored = SimpleDocumentStore.from_dict(store.to_dict())
        self.assertEqual(restored.get_node("n2").text, store.get_node("n2").text)
        self.assertEqual(restored.ref_doc_info, store.ref_doc_info)

    def test_delete_node_only(self):
        store = SimpleDocumentStore()
        store.add_documents(_nodes_with_metadata())
        store.delete_node("n3")
        self.assertIsNone(store.get_node("n3"))


class TestSimpleIndexStore(unittest.TestCase):

    def test_add_get_and_index_structs(self):
        store = SimpleIndexStore()
        struct = IndexDict()
        store.add_index_struct(struct)
        self.assertIs(store.get_index_struct(struct.index_id), struct)
        self.assertEqual(store.index_structs(), [struct])

    def test_index_structs_returns_list_copy(self):
        store = SimpleIndexStore()
        store.add_index_struct(IndexDict())
        result = store.index_structs()
        result.append("junk")
        self.assertEqual(len(store.index_structs()), 1)

    def test_delete_index_struct(self):
        store = SimpleIndexStore()
        struct = IndexDict()
        store.add_index_struct(struct)
        store.delete_index_struct(struct.index_id)
        self.assertIsNone(store.get_index_struct(struct.index_id))

    def test_to_from_dict_roundtrip(self):
        store = SimpleIndexStore()
        struct = IndexDict(nodes_dict={"n1": "文本"}, table={"kw": ["n1"]})
        store.add_index_struct(struct)
        restored = SimpleIndexStore.from_dict(store.to_dict())
        self.assertEqual(restored.index_structs()[0].nodes_dict, {"n1": "文本"})
        self.assertEqual(restored.index_structs()[0].table, {"kw": ["n1"]})


# ───────────────────────────── 组成 5 · SimpleVectorStore ─────────────────────────────


class TestSimpleVectorStore(unittest.TestCase):

    def setUp(self) -> None:
        self.nodes = _nodes_with_metadata()
        self.emb = MockEmbedding(16)
        self.store = SimpleVectorStore()
        self.store.add(self.nodes, [self.emb.get_text_embedding(n.text) for n in self.nodes])

    def test_data_four_dicts_populated(self):
        d = self.store.data
        self.assertEqual(set(d["embedding_dict"]), {"n1", "n2", "n3", "n4"})
        self.assertEqual(d["metadata_dict"]["n1"]["cat"], "线束")
        self.assertEqual(d["text"]["n4"], "电子电器成本占比测算。")

    def test_query_top_k_and_ordering(self):
        query = self.emb.get_query_embedding("线束 铜价 单价")
        hits = self.store.query(query, similarity_top_k=2)
        self.assertEqual(len(hits), 2)
        scores = [h.score for h in hits]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_query_respects_node_ids(self):
        query = self.emb.get_query_embedding("线束 铜价 单价")
        hits = self.store.query(query, node_ids={"n2"})
        self.assertEqual([h.node.node_id for h in hits], ["n2"])

    def test_delete_removes_from_all_dicts(self):
        self.store.delete("n3")
        self.assertNotIn("n3", self.store.data["embedding_dict"])
        self.assertNotIn("n3", self.store.data["text"])

    def test_delete_nodes_batch(self):
        self.store.delete_nodes(["n1", "n2"])
        self.assertEqual(len(self.store.data["embedding_dict"]), 2)

    def test_to_from_dict_roundtrip(self):
        restored = SimpleVectorStore.from_dict(self.store.to_dict())
        self.assertEqual(restored.data["text"]["n1"], self.store.data["text"]["n1"])


class TestMetadataFilters(unittest.TestCase):

    def _match(self, meta: dict, filters: MetadataFilters) -> bool:
        store = SimpleVectorStore()
        node = TextNode(text="x", metadata=meta)
        store.add([node], [[0.0] * 16])
        return len(store.query([0.0] * 16, filters=filters)) == 1

    def test_eq(self):
        self.assertTrue(self._match({"cat": "线束"},
                                    MetadataFilters([MetadataFilter("cat", "线束")])))
        self.assertFalse(self._match({"cat": "材料"},
                                     MetadataFilters([MetadataFilter("cat", "线束")])))

    def test_ne(self):
        f = MetadataFilters([MetadataFilter("cat", "线束", FilterOperator.NE)])
        self.assertTrue(self._match({"cat": "材料"}, f))
        self.assertFalse(self._match({"cat": "线束"}, f))

    def test_numeric_range(self):
        self.assertTrue(self._match({"price": 120},
            MetadataFilters([MetadataFilter("price", 100, FilterOperator.GT)])))
        self.assertFalse(self._match({"price": 80},
            MetadataFilters([MetadataFilter("price", 100, FilterOperator.GT)])))
        self.assertTrue(self._match({"price": 100},
            MetadataFilters([MetadataFilter("price", 100, FilterOperator.GTE)])))
        self.assertTrue(self._match({"price": 95},
            MetadataFilters([MetadataFilter("price", 100, FilterOperator.LT)])))
        self.assertTrue(self._match({"price": 100},
            MetadataFilters([MetadataFilter("price", 100, FilterOperator.LTE)])))

    def test_non_number_comparison_is_false(self):
        f = MetadataFilters([MetadataFilter("price", "高", FilterOperator.GT)])
        self.assertFalse(self._match({"price": 120}, f))

    def test_missing_field_is_false(self):
        f = MetadataFilters([MetadataFilter("absent", "x")])
        self.assertFalse(self._match({"cat": "线束"}, f))

    def test_in_and_nin(self):
        f_in = MetadataFilters([MetadataFilter("cat", ["线束", "采购"], FilterOperator.IN)])
        self.assertTrue(self._match({"cat": "采购"}, f_in))
        self.assertFalse(self._match({"cat": "电子"}, f_in))
        f_nin = MetadataFilters([MetadataFilter("cat", ["线束", "采购"], FilterOperator.NIN)])
        self.assertTrue(self._match({"cat": "电子"}, f_nin))

    def test_contains(self):
        f = MetadataFilters([MetadataFilter("cat", "线", FilterOperator.CONTAINS)])
        self.assertTrue(self._match({"cat": "线束"}, f))
        self.assertFalse(self._match({"cat": "材料"}, f))

    def test_and_condition(self):
        f = MetadataFilters([
            MetadataFilter("cat", "线束"),
            MetadataFilter("region", "华南"),
        ], condition="and")
        self.assertTrue(self._match({"cat": "线束", "region": "华南"}, f))
        self.assertFalse(self._match({"cat": "线束", "region": "华东"}, f))

    def test_or_condition(self):
        f = MetadataFilters([
            MetadataFilter("cat", "线束"),
            MetadataFilter("region", "华北"),
        ], condition="or")
        self.assertTrue(self._match({"cat": "材料", "region": "华北"}, f))
        self.assertFalse(self._match({"cat": "材料", "region": "华东"}, f))

    def test_nested_filters(self):
        nested = MetadataFilters([
            MetadataFilters([MetadataFilter("cat", "线束"), MetadataFilter("cat", "采购")],
                            condition="or"),
            MetadataFilter("region", "华南"),
        ], condition="and")
        self.assertTrue(self._match({"cat": "采购", "region": "华南"}, nested))
        self.assertFalse(self._match({"cat": "采购", "region": "华东"}, nested))


# ───────────────────────────── 组成 4 · StorageContext ─────────────────────────────


class TestStorageContext(unittest.TestCase):

    def test_from_defaults_creates_all_stores(self):
        ctx = StorageContext.from_defaults()
        self.assertIsInstance(ctx.docstore, SimpleDocumentStore)
        self.assertIsInstance(ctx.index_store, SimpleIndexStore)
        self.assertIsInstance(ctx.vector_store, SimpleVectorStore)
        self.assertIsInstance(ctx.kvstore, SimpleKVStore)

    def test_persist_and_from_persist_dir_roundtrip(self):
        ctx = StorageContext.from_defaults()
        ctx.docstore.add_documents(_nodes_with_metadata())
        ctx.kvstore.put("cfg", {"key": "值"})
        with tempfile.TemporaryDirectory() as tmp:
            ctx.persist(tmp)
            restored = StorageContext.from_persist_dir(tmp)
            self.assertEqual(restored.docstore.get_node("n1").text, "铜价上浮带动低压线束单价上涨。")
            self.assertEqual(restored.kvstore.get("cfg"), {"key": "值"})

    def test_from_defaults_persist_dir_loads_existing(self):
        ctx = StorageContext.from_defaults()
        ctx.docstore.add_documents(_nodes_with_metadata())
        with tempfile.TemporaryDirectory() as tmp:
            ctx.persist(tmp)
            loaded = StorageContext.from_defaults(persist_dir=tmp)
            self.assertEqual(loaded.docstore.get_node("n2").node_id, "n2")


# ───────────────────────────── 组成 4 · Indices ─────────────────────────────


_CORPUS = [
    Document(text="线束选型：铜价每上涨 10%，低压线束单价上浮 4% 到 6%。",
             metadata={"cat": "线束"}),
    Document(text="铝合金冲压件比钢板件轻 30%，材料单价高约 20%。",
             metadata={"cat": "材料"}),
    Document(text="比价前先对齐料号、税费与年降条款。",
             metadata={"cat": "采购"}),
    Document(text="电子电器成本占比随智能化提升到 35%。",
             metadata={"cat": "电子"}),
]


class TestVectorStoreIndex(unittest.TestCase):

    def test_from_documents_populates_docstore_and_store(self):
        index = VectorStoreIndex.from_documents(_CORPUS, embed_model=MockEmbedding(16))
        self.assertGreaterEqual(len(index.docstore.docs), 1)
        self.assertGreaterEqual(len(index.vector_store.data["embedding_dict"]), 1)

    def test_construct_with_nodes(self):
        nodes = [TextNode(text="线束 铜价 单价", node_id="x1"),
                 TextNode(text="铝合金 轻量化", node_id="x2")]
        index = VectorStoreIndex(nodes, embed_model=MockEmbedding(16))
        self.assertIn("x1", index.docstore.docs)

    def test_as_retriever_top_k(self):
        index = VectorStoreIndex.from_documents(_CORPUS, embed_model=MockEmbedding(16))
        retriever = index.as_retriever(similarity_top_k=2)
        hits = retriever.retrieve("线束 铜价 单价")
        self.assertEqual(len(hits), 2)
        self.assertIsNotNone(hits[0].score)

    def test_insert_adds_new_node(self):
        index = VectorStoreIndex.from_documents(_CORPUS[:2], embed_model=MockEmbedding(16))
        before = len(index.vector_store.data["embedding_dict"])
        index.insert(Document(text="新增：连接器报价波动。", metadata={"cat": "连接器"}))
        self.assertEqual(len(index.vector_store.data["embedding_dict"]), before + 1)

    def test_insert_nodes(self):
        index = VectorStoreIndex.from_documents(_CORPUS[:2], embed_model=MockEmbedding(16))
        index.insert_nodes([TextNode(text="直插节点文本", node_id="manual-1")])
        self.assertIn("manual-1", index.docstore.docs)

    def test_delete_ref_doc_removes_nodes(self):
        index = VectorStoreIndex.from_documents(_CORPUS, embed_model=MockEmbedding(16))
        ref_id = next(iter(index.docstore.ref_doc_info))
        index.delete_ref_doc(ref_id)
        for nid in index.docstore.ref_doc_info.get(ref_id, set()):
            self.assertNotIn(nid, index.vector_store.data["embedding_dict"])

    def test_refresh_ref_doc_replaces_old(self):
        index = VectorStoreIndex.from_documents(_CORPUS[:2], embed_model=MockEmbedding(16))
        ref_id = next(iter(index.docstore.ref_doc_info))
        old_node_ids = set(index.docstore.ref_doc_info[ref_id])
        index.refresh_ref_doc(Document(text="更新后的母文档正文", node_id=ref_id))
        new_node_ids = set(index.docstore.ref_doc_info.get(ref_id, set()))
        self.assertFalse(new_node_ids & old_node_ids)

    def test_index_struct_registred_in_index_store(self):
        index = VectorStoreIndex.from_documents(_CORPUS, embed_model=MockEmbedding(16))
        self.assertEqual(len(index.storage_context.index_store.index_structs()), 1)


class TestSummaryIndex(unittest.TestCase):

    def test_from_documents_stores_nodes(self):
        index = SummaryIndex.from_documents(_CORPUS)
        self.assertGreaterEqual(len(index.docstore.docs), 1)
        # 摘要索引不写向量库
        self.assertEqual(index.vector_store.data["embedding_dict"], {})

    def test_retriever_returns_all_nodes(self):
        index = SummaryIndex.from_documents(_CORPUS)
        hits = index.as_retriever().retrieve("任意查询")
        self.assertEqual(len(hits), len(index.docstore.docs))
        for hit in hits:
            self.assertIsNone(hit.score)


class TestKeywordTableIndex(unittest.TestCase):

    def test_table_built_from_keywords(self):
        index = KeywordTableIndex.from_documents(_CORPUS)
        self.assertGreaterEqual(len(index.index_struct.table), 1)
        for kw, node_ids in index.index_struct.table.items():
            self.assertTrue(node_ids)

    def test_retriever_hits_keyword(self):
        index = KeywordTableIndex.from_documents(_CORPUS)
        hits = index.as_retriever().retrieve("线束 铜价")
        self.assertGreaterEqual(len(hits), 1)

    def test_custom_keyword_extract_fn(self):
        def extract(text: str) -> list[str]:
            return ["自定义词"]

        index = KeywordTableIndex.from_documents(_CORPUS, keyword_extract_fn=extract)
        self.assertEqual(index.index_struct.table, {"自定义词": list(index.docstore.docs.keys())})


class TestIndexDict(unittest.TestCase):

    def test_defaults_and_roundtrip(self):
        struct = IndexDict(nodes_dict={"n1": "文本"}, summary="摘要", table={"kw": ["n1"]})
        restored = IndexDict.from_dict(struct.to_dict())
        self.assertEqual(restored.nodes_dict, {"n1": "文本"})
        self.assertEqual(restored.summary, "摘要")
        self.assertEqual(restored.table, {"kw": ["n1"]})

    def test_index_id_unique(self):
        self.assertNotEqual(IndexDict().index_id, IndexDict().index_id)


if __name__ == "__main__":
    unittest.main()

