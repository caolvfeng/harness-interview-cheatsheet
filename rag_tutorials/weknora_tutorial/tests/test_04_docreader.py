# -*- coding: utf-8 -*-
"""docreader.py 文档解析：md/txt/html/csv、HTML 转换、表格图片抽取、OCR stub。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_weknora import docreader  # noqa: E402
from mini_weknora.entities import ParsedKind  # noqa: E402


class TestParseDispatch(unittest.TestCase):
    def test_parse_markdown(self) -> None:
        doc = docreader.parse_document("a.md", "# 标题\n\n正文内容。")
        self.assertEqual(doc.kind, ParsedKind.MARKDOWN.value)
        self.assertIn("正文内容。", doc.markdown)
        self.assertEqual(doc.error, "")

    def test_parse_text(self) -> None:
        doc = docreader.parse_document("a.txt", "plain text")
        self.assertEqual(doc.kind, ParsedKind.TEXT.value)
        self.assertEqual(doc.markdown, "plain text")

    def test_parse_html(self) -> None:
        doc = docreader.parse_document("a.html", "<h1>Hi</h1><ul><li>x</li></ul>")
        self.assertEqual(doc.kind, ParsedKind.HTML.value)
        self.assertIn("# Hi", doc.markdown)
        self.assertIn("- x", doc.markdown)

    def test_parse_csv(self) -> None:
        doc = docreader.parse_document("a.csv", "a,b\n1,2\n")
        self.assertEqual(doc.kind, ParsedKind.CSV.value)
        self.assertEqual(doc.tables, [[["a", "b"], ["1", "2"]]])
        self.assertEqual(doc.blocks, ["1"])

    def test_unknown_extension_error(self) -> None:
        doc = docreader.parse_document("a.pdf", "whatever")
        self.assertEqual(doc.kind, ParsedKind.UNKNOWN.value)
        self.assertIn("unsupported file: a.pdf", doc.error)

    def test_empty_markdown_produces_no_blocks(self) -> None:
        doc = docreader.parse_document("a.md", "")
        self.assertEqual(doc.blocks, [])
        self.assertEqual(doc.tables, [])

    def test_csv_empty(self) -> None:
        doc = docreader._parse_csv("")
        self.assertEqual(doc.kind, ParsedKind.CSV.value)
        self.assertIn("empty csv", doc.error)


class TestHtmlToMarkdown(unittest.TestCase):
    def test_heading_levels(self) -> None:
        md = docreader.html_to_markdown("<h1>A</h1><h2>B</h2>")
        self.assertIn("# A", md)
        self.assertIn("## B", md)

    def test_list_items(self) -> None:
        md = docreader.html_to_markdown("<ul><li>x</li><li>y</li></ul>")
        self.assertIn("- x", md)
        self.assertIn("- y", md)

    def test_table_converted(self) -> None:
        md = docreader.html_to_markdown("<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>")
        self.assertIn("| A | B |", md)
        self.assertIn("| 1 | 2 |", md)

    def test_empty_source(self) -> None:
        self.assertEqual(docreader.html_to_markdown(""), "")


class TestExtractTablesImages(unittest.TestCase):
    def test_extract_pipe_table(self) -> None:
        text = "| A | B |\n|---|---|\n| 1 | 2 |\n"
        tables = docreader.extract_tables(text)
        self.assertEqual(tables, [[["A", "B"], ["1", "2"]]])

    def test_separator_row_skipped(self) -> None:
        text = "| A | B |\n|---:|---:|\n| 1 | 2 |\n"
        tables = docreader.extract_tables(text)
        self.assertEqual(tables, [[["A", "B"], ["1", "2"]]])
        self.assertNotIn(["---"], tables[0])

    def test_extract_images(self) -> None:
        imgs = docreader.extract_images("说明 ![alt](https://x/a.png) 续")
        self.assertEqual(imgs, [{"alt": "alt", "src": "https://x/a.png"}])

    def test_extract_images_none(self) -> None:
        self.assertEqual(docreader.extract_images("纯文本"), [])

    def test_image_collected_by_parse(self) -> None:
        doc = docreader.parse_document("a.md", "![logo](https://x/logo.png)")
        self.assertEqual(doc.images[0]["src"], "https://x/logo.png")


class TestOcrStub(unittest.TestCase):
    def test_ocr_fix_events(self) -> None:
        text, events = docreader.ocr_fix("编号 O l S B")
        self.assertEqual(text, "编号 0 1 5 8")
        self.assertEqual([e["from"] for e in events], ["O", "l", "S", "B"])

    def test_english_word_not_touched(self) -> None:
        text, events = docreader.ocr_fix("List")
        self.assertEqual(text, "List")
        self.assertEqual(events, [])

    def test_parse_runs_ocr_by_default(self) -> None:
        doc = docreader.parse_document("a.md", "值 O")
        self.assertTrue(doc.ocr_events)

    def test_ocr_disabled(self) -> None:
        doc = docreader.parse_document("a.md", "值 O", ocr=False)
        self.assertEqual(doc.ocr_events, [])


class TestParsedDocument(unittest.TestCase):
    def test_defaults(self) -> None:
        d = docreader.ParsedDocument()
        self.assertEqual(d.kind, ParsedKind.UNKNOWN.value)
        self.assertEqual(d.markdown, "")
        self.assertEqual(d.tables, [])
        self.assertEqual(d.images, [])
        self.assertEqual(d.blocks, [])
        self.assertEqual(d.ocr_events, [])
        self.assertEqual(d.error, "")


if __name__ == "__main__":
    unittest.main()
