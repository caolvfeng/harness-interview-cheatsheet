# -*- coding: utf-8 -*-
"""deepdoc.py：版面分类、分页、表格归并、OCR 回退计数、阅读顺序与数据类默认值。"""
import unittest

from mini_ragflow.deepdoc import (
    OCR_GLYPHS,
    Block,
    ParsedDoc,
    Table,
    classify_line,
    parse_document,
    reading_order,
)


class TestClassifyLine(unittest.TestCase):
    def test_title(self):
        self.assertEqual(classify_line("# 主标题"), "title")
        self.assertEqual(classify_line("## 副标题"), "title")

    def test_table(self):
        self.assertEqual(classify_line("| 供应商 | 报价 |"), "table")

    def test_figure(self):
        self.assertEqual(classify_line("[图 1 线束断面]"), "figure")
        self.assertEqual(classify_line("[FIGURE 2]"), "figure")

    def test_text(self):
        self.assertEqual(classify_line("普通正文段落"), "text")

    def test_blank(self):
        self.assertEqual(classify_line(""), "blank")
        self.assertEqual(classify_line("   "), "blank")


class TestParsePagination(unittest.TestCase):
    def test_two_pages_page_count_and_no(self):
        doc = parse_document("第一页正文\f第二页正文")
        self.assertEqual(doc.page_count, 2)
        self.assertEqual(len(doc.pages), 2)
        self.assertEqual([b.page_no for b in doc.blocks], [1, 2])
        self.assertEqual([b.text for b in doc.blocks], ["第一页正文", "第二页正文"])

    def test_single_page(self):
        doc = parse_document("只有一页")
        self.assertEqual(doc.page_count, 1)
        self.assertEqual(doc.blocks[0].page_no, 1)

    def test_block_order_numbered(self):
        doc = parse_document("甲\n乙\n丙")
        self.assertEqual([b.order for b in doc.blocks], [0, 1, 2])


class TestTableMerge(unittest.TestCase):
    def test_table_rows_header_body(self):
        doc = parse_document("# 标题\n| 供应商 | 报价 |\n| A 厂 | 12 元 |")
        self.assertEqual(len(doc.tables), 1)
        table = doc.tables[0]
        self.assertEqual(table.rows, [["供应商", "报价"], ["A 厂", "12 元"]])
        self.assertEqual(table.page_no, 1)

    def test_two_separate_tables(self):
        doc = parse_document(
            "| a | b |\n| 1 | 2 |\n中间文字\n| c | d |\n| 3 | 4 |"
        )
        self.assertEqual(len(doc.tables), 2)
        self.assertEqual(doc.tables[0].rows, [["a", "b"], ["1", "2"]])
        self.assertEqual(doc.tables[1].rows, [["c", "d"], ["3", "4"]])

    def test_table_cells_stripped(self):
        doc = parse_document("|  供应商  |  报价  |")
        self.assertEqual(doc.tables[0].rows, [["供应商", "报价"]])


class TestOcr(unittest.TestCase):
    def test_ocr_glyphs_content(self):
        self.assertEqual(
            OCR_GLYPHS,
            {"铜介": "铜价", "线柬": "线束", "良宰": "良率", "铝台金": "铝合金", "碳酸裡": "碳酸锂"},
        )

    def test_ocr_fixed_count_on_glyph_hit(self):
        doc = parse_document("线柬? 报价")
        self.assertEqual(doc.ocr_fixed, 1)

    def test_ocr_failed_on_unrepaired(self):
        doc = parse_document("无法识别 ???")
        self.assertEqual(doc.ocr_fixed, 0)
        self.assertEqual(doc.ocr_failed, 1)

    def test_ocr_false_skips_repair(self):
        doc = parse_document("线柬? 报价", ocr=False)
        self.assertEqual(doc.ocr_fixed, 0)
        self.assertEqual(doc.ocr_failed, 0)
        self.assertEqual(doc.blocks[0].text, "线柬? 报价")

    def test_ocr_repaired_line_keeps_original_text(self):
        # 实现现状：触发 OCR 的行即使命中错别字表，块内仍保留原文（见 _work/TEST_ISSUES.md）。
        doc = parse_document("良宰? 线柬?")
        self.assertEqual(doc.ocr_fixed, 2)
        self.assertEqual(doc.ocr_failed, 1)
        self.assertEqual(doc.blocks[0].text, "良宰? 线柬?")


class TestReadingOrder(unittest.TestCase):
    def _blocks(self):
        return [
            Block(type="text", text="右1", page_no=1, order=1, column=1),
            Block(type="text", text="左1", page_no=1, order=0, column=0),
            Block(type="text", text="左2", page_no=1, order=2, column=0),
        ]

    def test_default_order(self):
        blocks = self._blocks()
        ordered = reading_order(blocks)
        self.assertEqual([b.text for b in ordered], ["左1", "右1", "左2"])

    def test_two_column_order(self):
        blocks = self._blocks()
        ordered = reading_order(blocks, two_column=True)
        self.assertEqual([b.text for b in ordered], ["左1", "左2", "右1"])


class TestDataClasses(unittest.TestCase):
    def test_block_default_bbox(self):
        block = Block(type="text", text="正文")
        self.assertEqual(block.page_no, 0)
        self.assertEqual(block.bbox, (0.0, 1.0, 0.0, 1.0))
        self.assertEqual(block.order, 0)
        self.assertEqual(block.column, 0)

    def test_parsed_doc_defaults(self):
        doc = ParsedDoc(pages=[], tables=[], blocks=[])
        self.assertEqual(doc.ocr_fixed, 0)
        self.assertEqual(doc.ocr_failed, 0)
        self.assertEqual(doc.page_count, 0)

    def test_table_caption_default(self):
        table = Table(page_no=1, rows=[["a"]])
        self.assertEqual(table.caption, "")


if __name__ == "__main__":
    unittest.main()
