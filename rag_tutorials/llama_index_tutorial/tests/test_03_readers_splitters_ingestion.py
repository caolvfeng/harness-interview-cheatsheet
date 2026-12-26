# -*- coding: utf-8 -*-
"""tests/test_03_readers_splitters_ingestion.py

覆盖 RAG 组成：
  - 组成 2 读取：StringIterableReader / SimpleDirectoryReader（tempfile.TemporaryDirectory）
  - 组成 2 切分：SentenceSplitter（块数 / overlap / PREV-NEXT 血缘）、
    SentenceWindowNodeParser、HierarchicalNodeParser + get_leaf_nodes
  - 组成 2 摄取：IngestionPipeline 三种 DocstoreStrategy 与 IngestionCache 命中计数

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - readers/base.py / readers/string_iterable.py / readers/file/base.py
  - node_parser/interface.py / node_parser/text/sentence.py /
    node_parser/text/sentence_window.py / node_parser/relational/hierarchical.py
  - ingestion/pipeline.py（DocstoreStrategy / IngestionPipeline）/ ingestion/cache.py

对应 mini 模块：``mini_llamaindex.readers`` / ``mini_llamaindex.splitters`` /
``mini_llamaindex.ingestion``。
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
    DocstoreStrategy,
    HierarchicalNodeParser,
    IngestionCache,
    IngestionPipeline,
    NodeRelationship,
    SentenceSplitter,
    SentenceWindowNodeParser,
    SimpleDirectoryReader,
    SimpleDocumentStore,
    SimpleVectorStore,
    StringIterableReader,
    TextNode,
    get_leaf_nodes,
)
from mini_llamaindex.embeddings import MockEmbedding  # noqa: E402


# ───────────────────────────── 组成 2 · Readers ─────────────────────────────


class TestStringIterableReader(unittest.TestCase):

    def test_load_data_returns_document_per_text(self):
        reader = StringIterableReader()
        docs = reader.load_data(["第一段文本", "第二段文本"])
        self.assertEqual(len(docs), 2)
        self.assertIsInstance(docs[0], Document)
        self.assertEqual(docs[0].text, "第一段文本")
        self.assertEqual(docs[1].text, "第二段文本")

    def test_explicit_doc_ids(self):
        reader = StringIterableReader()
        docs = reader.load_data(["甲", "乙"], doc_ids=["doc-a", "doc-b"])
        self.assertEqual(docs[0].node_id, "doc-a")
        self.assertEqual(docs[1].node_id, "doc-b")

    def test_default_doc_id_is_uuid(self):
        reader = StringIterableReader()
        docs = reader.load_data(["x"])
        self.assertEqual(len(docs[0].node_id), 36)

    def test_doc_ids_shorter_than_texts(self):
        reader = StringIterableReader()
        docs = reader.load_data(["a", "b", "c"], doc_ids=["only-one"])
        self.assertEqual(docs[0].node_id, "only-one")
        self.assertEqual(len(docs[1].node_id), 36)


class TestSimpleDirectoryReader(unittest.TestCase):

    def _write(self, directory: Path, files: dict[str, str]) -> None:
        for name, text in files.items():
            (directory / name).write_text(text, encoding="utf-8")

    def test_reads_txt_and_md_sorted(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self._write(base, {"b.txt": "文件 B 正文", "a.md": "文件 A 正文", "c.bin": "二进制"})
            docs = SimpleDirectoryReader(base).load_data()
            self.assertEqual(len(docs), 2)
            # 按相对路径排序：a.md 在 b.txt 前
            self.assertEqual(docs[0].metadata["file_name"], "a.md")
            self.assertEqual(docs[1].metadata["file_name"], "b.txt")

    def test_metadata_file_path_and_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "sub").mkdir()
            self._write(base / "sub", {"inner.txt": "内层正文"})
            docs = SimpleDirectoryReader(base, recursive=True).load_data()
            inner = next(d for d in docs if d.metadata["file_name"] == "inner.txt")
            self.assertEqual(inner.metadata["file_path"], "sub/inner.txt")
            self.assertEqual(inner.metadata["file_name"], "inner.txt")

    def test_text_read_and_newline_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "doc.txt").write_bytes("行一\r\n行二\r\n".encode("utf-8"))
            docs = SimpleDirectoryReader(base).load_data()
            self.assertIn("行一", docs[0].text)
            self.assertIn("行二", docs[0].text)
            self.assertNotIn("\r", docs[0].text)

    def test_required_exts_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self._write(base, {"a.txt": "t", "b.md": "m", "c.log": "l"})
            docs = SimpleDirectoryReader(base, required_exts=[".md"]).load_data()
            self.assertEqual([d.metadata["file_name"] for d in docs], ["b.md"])

    def test_exclude_file_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self._write(base, {"keep.txt": "k", "skip.txt": "s"})
            docs = SimpleDirectoryReader(base, exclude=["skip.txt"]).load_data()
            self.assertEqual([d.metadata["file_name"] for d in docs], ["keep.txt"])

    def test_filename_as_id_uses_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self._write(base, {"doc.txt": "正文"})
            docs = SimpleDirectoryReader(base, filename_as_id=True).load_data()
            self.assertTrue(docs[0].node_id.endswith("doc.txt"))
            self.assertTrue(Path(docs[0].node_id).is_absolute())

    def test_missing_directory_returns_empty(self):
        reader = SimpleDirectoryReader(Path(tempfile.gettempdir()) / "no-such-dir-xyz")
        self.assertEqual(reader.load_data(), [])


# ───────────────────────────── 组成 2 · SentenceSplitter ─────────────────────────────


class TestSentenceSplitter(unittest.TestCase):

    def setUp(self) -> None:
        self.text = (
            "线束选型：铜价每上涨 10%，低压线束单价上涨 4% 到 6%。"
            "材料选型：铝合金冲压件比钢板件轻 30% 左右。"
            "报价分析：比价前先对齐料号、税费与年降条款。"
        )

    def test_split_text_nonempty_and_bound(self):
        splitter = SentenceSplitter(chunk_size=20, chunk_overlap=4)
        chunks = splitter.split_text(self.text)
        self.assertGreaterEqual(len(chunks), 1)
        for chunk in chunks:
            self.assertTrue(chunk.strip())

    def test_split_text_empty_returns_empty(self):
        self.assertEqual(SentenceSplitter().split_text(""), [])

    def test_get_nodes_carry_source_and_chain(self):
        doc = Document(text=self.text, metadata={"cat": "线束"})
        nodes = SentenceSplitter(chunk_size=20, chunk_overlap=4).get_nodes_from_documents([doc])
        self.assertGreaterEqual(len(nodes), 1)
        for node in nodes:
            self.assertEqual(node.metadata["cat"], "线束")
            self.assertEqual(node.source_node.node_id, doc.node_id)
        # PREVIOUS / NEXT 互指成链
        for prev, nxt in zip(nodes, nodes[1:]):
            self.assertEqual(prev.next_node.node_id, nxt.node_id)
            self.assertEqual(nxt.prev_node.node_id, prev.node_id)

    def test_node_text_comes_from_document(self):
        doc = Document(text="独立一句正文。")
        nodes = SentenceSplitter().get_nodes_from_documents([doc])
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0].text, "独立一句正文。")

    def test_transform_accepts_document_or_node(self):
        splitter = SentenceSplitter(chunk_size=20, chunk_overlap=4)
        doc = Document(text=self.text)
        nodes = splitter.transform([doc])
        self.assertIsInstance(nodes[0], TextNode)

    def test_overlap_adjacent_chunks_share_tail_token(self):
        splitter = SentenceSplitter(chunk_size=12, chunk_overlap=3)
        chunks = splitter.split_text(self.text)
        if len(chunks) > 1:
            tail = chunks[0].split()[-1] if chunks[0].split() else chunks[0][-1]
            self.assertIn(tail, chunks[1])


class TestSentenceWindowNodeParser(unittest.TestCase):

    def test_one_node_per_sentence(self):
        text = "第一句。第二句。第三句。"
        doc = Document(text=text, metadata={"cat": "材料"})
        nodes = SentenceWindowNodeParser(window_size=1).get_nodes_from_documents([doc])
        self.assertEqual(len(nodes), 3)
        for node in nodes:
            self.assertEqual(node.metadata["cat"], "材料")

    def test_window_metadata_and_original_text(self):
        doc = Document(text="甲句。乙句。丙句。")
        nodes = SentenceWindowNodeParser(window_size=1).get_nodes_from_documents([doc])
        self.assertEqual(nodes[0].metadata["original_text"], "甲句。")
        self.assertIn("甲句。", nodes[0].metadata["window"])
        self.assertIn("乙句。", nodes[0].metadata["window"])
        # 中间句带前后邻居
        self.assertIn("甲句。", nodes[1].metadata["window"])
        self.assertIn("丙句。", nodes[1].metadata["window"])

    def test_window_source_and_chain(self):
        doc = Document(text="甲。乙。丙。")
        nodes = SentenceWindowNodeParser().get_nodes_from_documents([doc])
        self.assertEqual(nodes[0].source_node.node_id, doc.node_id)
        self.assertEqual(nodes[1].prev_node.node_id, nodes[0].node_id)


class TestHierarchicalNodeParser(unittest.TestCase):

    def test_levels_and_parent_child_links(self):
        doc = Document(text="句子一。句子二。句子三。句子四。句子五。句子六。")
        parser = HierarchicalNodeParser(chunk_sizes=(6, 2))
        nodes = parser.get_nodes_from_documents([doc])
        parents = [n for n in nodes if n.metadata.get("level") == 0]
        leaves = [n for n in nodes if n.metadata.get("level") == 1]
        self.assertGreaterEqual(len(parents), 1)
        self.assertGreaterEqual(len(leaves), 1)
        for parent in parents:
            self.assertGreaterEqual(len(parent.child_nodes), 1)
        for leaf in leaves:
            self.assertIsNotNone(leaf.parent_node)
            self.assertEqual(leaf.metadata["chunk_size"], 2)

    def test_get_leaf_nodes_returns_only_leaves(self):
        doc = Document(text="句子一。句子二。句子三。句子四。")
        nodes = HierarchicalNodeParser(chunk_sizes=(6, 2)).get_nodes_from_documents([doc])
        leaves = get_leaf_nodes(nodes)
        for leaf in leaves:
            self.assertNotIn(NodeRelationship.CHILD, leaf.relationships)
        # 叶子数与层级 1 节点数一致
        self.assertEqual(len(leaves), sum(1 for n in nodes if n.metadata.get("level") == 1))


# ───────────────────────────── 组成 2 · IngestionPipeline ─────────────────────────────


class TestIngestionCache(unittest.TestCase):

    def test_miss_then_hit(self):
        cache = IngestionCache()
        self.assertIsNone(cache.get("k1"))
        self.assertEqual(cache.misses, 1)
        nodes = [TextNode(text="缓存节点")]
        cache.put("k1", nodes)
        got = cache.get("k1")
        self.assertEqual(got, nodes)
        self.assertEqual(cache.hits, 1)

    def test_get_returns_copy(self):
        cache = IngestionCache()
        nodes = [TextNode(text="x")]
        cache.put("k", nodes)
        got = cache.get("k")
        got.append(TextNode(text="篡改"))
        self.assertEqual(len(cache.get("k")), 1)

    def test_seed_cache(self):
        seed = {"k": [TextNode(text="种子")]}
        cache = IngestionCache(nodes=seed)
        self.assertEqual(cache.get("k")[0].text, "种子")


class TestIngestionPipeline(unittest.TestCase):

    def _docs(self) -> list[Document]:
        return [
            Document(text="线束选型：铜价上涨带动单价上浮。", metadata={"cat": "线束"}),
            Document(text="铝合金冲压件比钢板件轻三成左右。", metadata={"cat": "材料"}),
        ]

    def test_run_transforms_and_report(self):
        pipe = IngestionPipeline(transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)])
        out = pipe.run(self._docs())
        self.assertGreaterEqual(len(out), 1)
        report = pipe.last_report
        self.assertEqual(report["documents"], 2)
        self.assertEqual(report["cache_hits"], 0)
        self.assertEqual(report["duplicates_skipped"], 0)
        self.assertEqual(report["nodes_out"], len(out))

    def test_second_run_hits_cache(self):
        pipe = IngestionPipeline(transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)])
        first = pipe.run(self._docs())
        second = pipe.run(self._docs())
        self.assertEqual(pipe.last_report["cache_hits"], 2)
        self.assertEqual(len(second), len(first))

    def test_vector_store_and_embed_model_write(self):
        store = SimpleVectorStore()
        emb = MockEmbedding(16)
        pipe = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            vector_store=store, embed_model=emb,
        )
        out = pipe.run(self._docs())
        self.assertEqual(len(store.data["embedding_dict"]), len(out))
        for node in out:
            self.assertIn(node.node_id, store.data["text"])

    def test_pipeline_with_docstore_registers_nodes(self):
        docstore = SimpleDocumentStore()
        pipe = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore,
        )
        out = pipe.run(self._docs())
        for node in out:
            self.assertIsNotNone(docstore.get_node(node.node_id))

    def test_upserts_skip_already_seen_document(self):
        """规格 §8：UPSERTS 遇到已存在文档直接跳过（不重跑、不重复入库）。

        复现：新管线（空缓存）复用同一 docstore 再次 run 相同文档。
        期望：duplicates_skipped == 文档数，nodes_out == 0，docstore 节点数不增长。
        """
        docstore = SimpleDocumentStore()
        p1 = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore, docstore_strategy=DocstoreStrategy.UPSERTS,
        )
        p1.run(self._docs())
        before = len(docstore.docs)
        p2 = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore, docstore_strategy=DocstoreStrategy.UPSERTS,
        )
        out2 = p2.run(self._docs())
        self.assertEqual(p2.last_report["duplicates_skipped"], 2)
        self.assertEqual(len(out2), 0)
        self.assertEqual(len(docstore.docs), before)

    def test_duplicates_only_skips_already_seen_document(self):
        """规格 §8：DUPLICATES_ONLY 跳过已处理文档。"""
        docstore = SimpleDocumentStore()
        p1 = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore, docstore_strategy=DocstoreStrategy.DUPLICATES_ONLY,
        )
        p1.run(self._docs())
        p2 = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore, docstore_strategy=DocstoreStrategy.DUPLICATES_ONLY,
        )
        out2 = p2.run(self._docs())
        self.assertEqual(p2.last_report["duplicates_skipped"], 2)
        self.assertEqual(len(out2), 0)

    def test_update_strategy_deletes_old_nodes(self):
        """规格 §8：UPDATE 策略删除旧节点后重算。"""
        docstore = SimpleDocumentStore()
        p1 = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore, docstore_strategy=DocstoreStrategy.UPDATE,
        )
        p1.run(self._docs())
        before = len(docstore.docs)
        p2 = IngestionPipeline(
            transformations=[SentenceSplitter(chunk_size=20, chunk_overlap=4)],
            docstore=docstore, docstore_strategy=DocstoreStrategy.UPDATE,
        )
        p2.run(self._docs())
        # 旧节点应被删除后重建：节点数不翻倍
        self.assertLessEqual(len(docstore.docs), before)


if __name__ == "__main__":
    unittest.main()
