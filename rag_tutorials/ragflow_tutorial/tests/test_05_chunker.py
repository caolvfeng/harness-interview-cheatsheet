# -*- coding: utf-8 -*-
"""chunker.py：8 种分块模板语义、naive 窗口/重叠、未知方法报错与 Chunk 字段 / 统计。"""
import unittest

from mini_ragflow.chunker import CHUNK_METHODS, chunk_document, chunk_stats
from mini_ragflow.deepdoc import Block, ParsedDoc, Table
from mini_ragflow.embedding import estimate_tokens
from mini_ragflow.entities import Document
from mini_ragflow.errors import ValidationError


def _doc(name="demo.pdf", parser_id="naive"):
    return Document(
        id="doc-0001", kb_id="kb-0001", tenant_id="tenant-0001",
        name=name, parser_id=parser_id,
    )


def _parsed(blocks, tables=None):
    return ParsedDoc(pages=[""], tables=tables or [], blocks=blocks)


def _block(text, page=1, order=0, kind="text"):
    return Block(type=kind, text=text, page_no=page, order=order)


class TestChunkMethodsConstant(unittest.TestCase):
    def test_eight_methods(self):
        self.assertEqual(
            CHUNK_METHODS,
            ("naive", "qa", "table", "laws", "manual", "book", "paper", "one"),
        )


class TestTemplateQa(unittest.TestCase):
    def test_qa_pairs_question_answer(self):
        parsed = _parsed([
            _block("问：线束成本多少", order=0),
            _block("答：12 元", order=1),
            _block("问：铜价呢", order=2),
            _block("答：3 元", order=3),
        ])
        chunks = chunk_document(_doc("qa"), parsed, method="qa")
        self.assertEqual(len(chunks), 2)
        self.assertIn("问：线束成本多少", chunks[0].content)
        self.assertIn("答：12 元", chunks[0].content)
        self.assertIn("问：铜价呢", chunks[1].content)
        self.assertIn("答：3 元", chunks[1].content)

    def test_qa_unpaired_question_leftover(self):
        parsed = _parsed([_block("问：没有回答的问题", order=0)])
        chunks = chunk_document(_doc("qa"), parsed, method="qa")
        self.assertEqual(len(chunks), 1)
        self.assertIn("问：没有回答的问题", chunks[0].content)


class TestTemplateTable(unittest.TestCase):
    def test_table_chunk_has_header_prefix(self):
        tables = [Table(page_no=1, rows=[["供应商", "报价"], ["A 厂", "12 元"], ["B 厂", "9 元"]])]
        chunks = chunk_document(_doc("table"), _parsed([], tables=tables), method="table")
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0].content, "供应商 | 报价 :: A 厂 | 12 元")
        self.assertTrue(chunks[0].content.startswith("供应商 | 报价 :: "))
        self.assertEqual(chunks[1].content, "供应商 | 报价 :: B 厂 | 9 元")


class TestTemplateLaws(unittest.TestCase):
    def test_laws_split_by_article(self):
        parsed = _parsed([
            _block("第一条 总则 适用范围", order=0),
            _block("第二条 报价规则", order=1),
        ])
        chunks = chunk_document(_doc("laws"), parsed, method="laws")
        self.assertEqual(len(chunks), 2)
        self.assertIn("第一条", chunks[0].content)
        self.assertIn("第二条", chunks[1].content)


class TestTemplateHeading(unittest.TestCase):
    def test_manual_title_path(self):
        parsed = _parsed([
            _block("# 章节一", kind="title", order=0),
            _block("正文甲", order=1),
            _block("## 小节一", kind="title", order=2),
            _block("正文乙", order=3),
        ])
        chunks = chunk_document(_doc("manual"), parsed, method="manual")
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0].title_path, "章节一")
        self.assertEqual(chunks[1].title_path, "章节一 / 小节一")
        self.assertIn("正文甲", chunks[0].content)
        self.assertIn("正文乙", chunks[1].content)

    def test_book_uses_heading_splitter(self):
        parsed = _parsed([
            _block("# 第一章", kind="title", order=0),
            _block("正文", order=1),
        ])
        chunks = chunk_document(_doc("book"), parsed, method="book")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].title_path, "第一章")

    def test_paper_uses_heading_splitter(self):
        parsed = _parsed([
            _block("# 引言", kind="title", order=0),
            _block("正文", order=1),
        ])
        chunks = chunk_document(_doc("paper"), parsed, method="paper")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].title_path, "引言")


class TestTemplateOne(unittest.TestCase):
    def test_one_whole_document_single_chunk(self):
        parsed = _parsed([_block("甲", order=0), _block("乙", order=1)])
        chunks = chunk_document(_doc("one"), parsed, method="one")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].content, "甲\n乙")
        self.assertEqual(chunks[0].page_num, 1)


class TestTemplateNaive(unittest.TestCase):
    def test_naive_overlap_zero(self):
        blocks = [_block(f"段{i}内容" * 5, order=i) for i in range(3)]
        chunks = chunk_document(_doc(), _parsed(blocks), chunk_token_num=20, overlap=0)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[1].content, blocks[1].text)

    def test_naive_overlap_carries_tail(self):
        blocks = [_block(f"段{i}内容" * 5, order=i) for i in range(3)]
        chunks = chunk_document(_doc(), _parsed(blocks), chunk_token_num=20, overlap=4)
        self.assertEqual(len(chunks), 3)
        self.assertTrue(len(chunks[1].content) > len(blocks[1].text))
        self.assertTrue(chunks[1].content.startswith(chunks[0].content[-5:]))

    def test_naive_method_defaults_to_parser_id(self):
        blocks = [_block("正文片段", order=0)]
        chunks = chunk_document(_doc("naive"), _parsed(blocks))
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].metadata["chunk_method"], "naive")


class TestUnknownMethod(unittest.TestCase):
    def test_unknown_method_raises(self):
        parsed = _parsed([_block("x", order=0)])
        with self.assertRaises(ValidationError) as ctx:
            chunk_document(_doc(), parsed, method="xyz")
        self.assertEqual(str(ctx.exception), "unknown chunk method: xyz")

    def test_method_not_in_tuple(self):
        self.assertNotIn("xyz", CHUNK_METHODS)


class TestChunkFields(unittest.TestCase):
    def _one_chunk(self):
        parsed = _parsed([_block("线束与铜价", page=1, order=0)])
        return chunk_document(_doc("报价.pdf"), parsed, method="naive")[0]

    def test_id_format(self):
        chunk = self._one_chunk()
        self.assertRegex(chunk.id, r"^chunk-\d{4}$")

    def test_doc_name(self):
        chunk = self._one_chunk()
        self.assertEqual(chunk.doc_name, "报价.pdf")
        self.assertEqual(chunk.metadata["doc_name"], "报价.pdf")

    def test_metadata_keys(self):
        chunk = self._one_chunk()
        self.assertEqual(
            set(chunk.metadata.keys()),
            {"doc_id", "kb_id", "doc_name", "page_num", "chunk_method"},
        )
        self.assertEqual(chunk.metadata["doc_id"], "doc-0001")
        self.assertEqual(chunk.metadata["kb_id"], "kb-0001")

    def test_content_with_weight_form(self):
        chunk = self._one_chunk()
        self.assertEqual(
            chunk.content_with_weight, "报价.pdf##1##线束与铜价"
        )

    def test_tokens_and_positions(self):
        chunk = self._one_chunk()
        self.assertEqual(chunk.tokens, estimate_tokens("线束与铜价"))
        self.assertEqual(chunk.positions, [[1, 0, 1, 0.0, 1.0]])

    def test_chunk_ids_sequential(self):
        parsed = _parsed([_block("甲", order=0), _block("乙", order=1), _block("丙", order=2)])
        chunks = chunk_document(_doc(), parsed, method="one")
        self.assertEqual(len(chunks), 1)
        parsed2 = _parsed([_block("丁", order=0)])
        chunks2 = chunk_document(_doc(), parsed2, method="one")
        self.assertGreater(chunks2[0].id, chunks[0].id)


class TestChunkStats(unittest.TestCase):
    def test_stats_keys_and_values(self):
        parsed = _parsed([_block("甲乙丙丁", order=0), _block("甲乙丙丁戊己", order=1)])
        chunks = chunk_document(_doc(), parsed, method="one")
        stats = chunk_stats(chunks)
        self.assertEqual(
            set(stats.keys()), {"chunks", "tokens", "avg_tokens", "max_tokens", "pages"}
        )
        self.assertEqual(stats["chunks"], 1)
        self.assertEqual(stats["tokens"], chunks[0].tokens)
        self.assertEqual(stats["max_tokens"], chunks[0].tokens)
        self.assertEqual(stats["pages"], [1])

    def test_stats_multi_chunk(self):
        tables = [Table(page_no=1, rows=[["供应商", "报价"], ["A 厂", "12 元"], ["B 厂", "9 元"]])]
        chunks = chunk_document(_doc("table"), _parsed([], tables=tables), method="table")
        stats = chunk_stats(chunks)
        self.assertEqual(stats["chunks"], 2)
        self.assertEqual(stats["tokens"], sum(c.tokens for c in chunks))
        self.assertEqual(stats["max_tokens"], max(c.tokens for c in chunks))
        self.assertEqual(stats["pages"], [1])

    def test_stats_empty(self):
        stats = chunk_stats([])
        self.assertEqual(stats["chunks"], 0)
        self.assertEqual(stats["tokens"], 0)
        self.assertEqual(stats["avg_tokens"], 0.0)
        self.assertEqual(stats["max_tokens"], 0)
        self.assertEqual(stats["pages"], [])


if __name__ == "__main__":
    unittest.main()
