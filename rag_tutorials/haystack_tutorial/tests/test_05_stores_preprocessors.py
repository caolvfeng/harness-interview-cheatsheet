# -*- coding: utf-8 -*-
"""tests/test_05_stores_converters_preprocessors.py

覆盖组成 4「文档存储与入库前处理」：
  - TextFileToDocument：读 utf-8-sig 文本文件，meta 写 file_path，id 同真实
  - DocumentCleaner：去多余空白 / 空行 / 首尾空格
  - DocumentSplitter：word / passage / function(splitting_function 收到 str) 三种切分，
    子文档 id 为内容哈希、meta 含 source_id / split_id / split_idx_start，overlap 的 _split_overlap
  - InMemoryDocumentStore：write/filter/count/delete、DuplicatePolicy(NONE/SKIP/OVERWRITE/FAIL)、
    filters（==, in, >=, and/or/not）、FilterPolicy(REPLACE/MERGE 的 AND 组合)、expit、save/load
  - DocumentWriter：把文档写入/写回去重语义

对应真实源码：haystack/document_stores/in_memory/document_store.py、haystack/components/{converters,preprocessors,writers}/
对应 mini 模块：mini_haystack.converters / preprocessors / document_store / retrievers.DocumentWriter

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    Document, DocumentCleaner, DocumentSplitter, DocumentWriter, DuplicateDocumentError, DuplicatePolicy,
    FilterError, FilterPolicy, InMemoryDocumentStore, TextFileToDocument, apply_filter_policy, document_matches_filter,
    expit,
)

TEXTS = [
    ("线束报价：铜价联动，季度调价。", {"key": "cost", "cat": "线束", "dept": "采购", "year": 2026}),
    ("铝件调价按季度均价结算。", {"key": "alum", "cat": "材料", "dept": "材料", "year": 2025}),
    ("BOM 成本测算包含材料费、工序费与物流费。", {"key": "bom", "cat": "成本", "dept": "成本", "year": 2026}),
]
DOCS = [Document(content=c, meta=m) for c, m in TEXTS]


class TestConverter(unittest.TestCase):
    def test_text_file_to_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            fp = os.path.join(tmp, "线束报价.txt")
            Path(fp).write_text("铜价  联动\n第二行", encoding="utf-8-sig")
            res = TextFileToDocument().run(sources=[fp])
            docs = res["documents"]
            self.assertEqual(len(docs), 1)
            self.assertEqual(docs[0].content, "铜价  联动\n第二行")
            self.assertEqual(docs[0].meta["file_path"], "线束报价.txt")  # 真实只记文件名


class TestCleaner(unittest.TestCase):
    def test_cleaner_strip_and_blank(self):
        c = DocumentCleaner(remove_extra_whitespaces=True, remove_empty_lines=True, strip_whitespaces=True)
        res = c.run(documents=[Document(content="  线束 报价\t\t明细\n\n\n第一行  \n  第二行  "), Document(content="   "), Document(content="c")])
        self.assertEqual(res["documents"][0].content, "线束 报价 明细 第一行 第二行")  # 换行在 remove_extra_whitespaces 下被折叠为空格
        self.assertEqual(len(res["documents"]), 3)  # 空文档保留（内容为空串），不静默丢弃

    def test_cleaner_keep_blank(self):
        c = DocumentCleaner(remove_empty_lines=False, strip_whitespaces=False)
        res = c.run(documents=[Document(content="a\n\nb")])
        self.assertEqual(res["documents"][0].content, "a b")


class TestSplitter(unittest.TestCase):
    def test_word_split_with_overlap(self):
        text = "线束选型 需核对 端子 与 护套 的匹配 端子压接高度 是关键 参数"
        res = DocumentSplitter(split_by="word", split_length=4, split_overlap=1).run(documents=[Document(content=text, id="p1", meta={"k": 1})])
        docs = res["documents"]
        self.assertTrue(len(docs) >= 2)
        self.assertEqual(docs[0].content.split(), ["线束选型", "需核对", "端子", "与"])
        self.assertEqual(docs[1].content.split()[0], "与")  # overlap 1
        self.assertEqual(docs[0].meta["source_id"], "p1")
        self.assertEqual(docs[0].meta["split_id"], 0)
        self.assertEqual(docs[0].meta["split_idx_start"], 0)
        self.assertRegex(docs[0].id, r"^[0-9a-f]{64}$")
        self.assertNotEqual(docs[0].id, docs[1].id)

    def test_passage_split(self):
        res = DocumentSplitter(split_by="passage", split_length=2, split_overlap=0).run(documents=[Document(content="a。\n\nb。\n\nc。")])
        self.assertEqual([d.content for d in res["documents"]], ["a。\n\nb。\n\n", "c。"])

    def test_function_split_receives_str(self):
        seen: list = []

        def splitter(text):
            seen.append(text)
            return [seg for seg in text.split("。") if seg]

        res = DocumentSplitter(split_by="function", split_length=1, splitting_function=splitter).run(documents=[Document(content="甲。乙。", id="s1")])
        self.assertEqual(seen, ["甲。乙。"])
        self.assertEqual([d.content for d in res["documents"]], ["甲", "乙"])  # 切分函数返回即内容，分隔符由函数自己决定
        self.assertTrue(all(d.meta["source_id"] == "s1" for d in res["documents"]))

    def test_invalid_split_by(self):
        with self.assertRaises(ValueError):
            DocumentSplitter(split_by="paragraph")
        with self.assertRaises(ValueError):
            DocumentSplitter(split_by="function")  # 缺 splitting_function


class TestStoreWriteAndFilter(unittest.TestCase):
    def test_write_count_delete(self):
        s = InMemoryDocumentStore()
        self.assertEqual(s.write_documents(DOCS), 3)
        self.assertEqual(s.count_documents(), 3)
        s.delete_documents([DOCS[0].id])
        self.assertEqual(s.count_documents(), 2)

    def test_duplicate_policies(self):
        s = InMemoryDocumentStore()
        s.write_documents(DOCS)
        changed = [Document(content="改过的内容", id=DOCS[0].id, meta=DOCS[0].meta)]
        with self.assertRaises(DuplicateDocumentError):
            s.write_documents(changed, policy=DuplicatePolicy.NONE)  # NONE 等价 FAIL
        s.write_documents(changed, policy=DuplicatePolicy.SKIP)
        self.assertNotEqual(s.filter_documents(filters={"field": "id", "operator": "==", "value": DOCS[0].id})[0].content, "改过的内容")
        s.write_documents(changed, policy=DuplicatePolicy.OVERWRITE)
        self.assertEqual(s.filter_documents(filters={"field": "id", "operator": "==", "value": DOCS[0].id})[0].content, "改过的内容")
        with self.assertRaises(DuplicateDocumentError):
            s.write_documents([changed[0]], policy=DuplicatePolicy.FAIL)

    def test_simple_filters(self):
        s = InMemoryDocumentStore()
        s.write_documents(DOCS)
        self.assertEqual([d.meta["key"] for d in s.filter_documents({"field": "meta.cat", "operator": "==", "value": "线束"})], ["cost"])
        self.assertEqual(len(s.filter_documents({"field": "meta.year", "operator": ">=", "value": 2026})), 2)
        self.assertEqual(len(s.filter_documents({"field": "meta.cat", "operator": "in", "value": ["线束", "成本"]})), 2)
        self.assertEqual(len(s.filter_documents({"field": "meta.dept", "operator": "!=", "value": "采购"})), 2)

    def test_logic_filters(self):
        s = InMemoryDocumentStore()
        s.write_documents(DOCS)
        f = {"operator": "AND", "conditions": [
            {"field": "meta.dept", "operator": "==", "value": "采购"},
            {"field": "meta.year", "operator": "==", "value": 2026},
        ]}
        self.assertEqual(len(s.filter_documents(f)), 1)
        f2 = {"operator": "OR", "conditions": [
            {"field": "meta.cat", "operator": "==", "value": "材料"},
            {"field": "meta.cat", "operator": "==", "value": "成本"},
        ]}
        self.assertEqual(len(s.filter_documents(f2)), 2)
        f3 = {"operator": "NOT", "conditions": [{"field": "meta.cat", "operator": "==", "value": "线束"}]}
        self.assertEqual(len(s.filter_documents(f3)), 2)

    def test_unknown_operator_raises_filter_error(self):
        with self.assertRaises(FilterError):
            document_matches_filter({"field": "meta.cat", "operator": "??", "value": "x"}, DOCS[0])

    def test_filter_policy(self):
        acl = {"field": "meta.dept", "operator": "==", "value": "采购"}
        rt = {"field": "meta.year", "operator": "==", "value": 2026}
        merged = apply_filter_policy(FilterPolicy.MERGE, acl, rt)
        self.assertEqual(merged["operator"], "AND")
        self.assertEqual(apply_filter_policy(FilterPolicy.REPLACE, acl, rt), rt)
        self.assertEqual(apply_filter_policy(FilterPolicy.REPLACE, acl, None), acl)
        self.assertEqual(apply_filter_policy(FilterPolicy.MERGE, acl, None), acl)

    def test_string_policy_falls_back_to_replace(self):
        self.assertEqual(apply_filter_policy("merge", {"a": 1}, {"b": 2}), {"b": 2})

    def test_expit(self):
        self.assertAlmostEqual(expit(0.0), 0.5)
        self.assertGreater(expit(10), 0.999)

    def test_save_and_load_disk(self):
        s = InMemoryDocumentStore()
        s.write_documents(DOCS)
        with tempfile.TemporaryDirectory() as tmp:
            fp = os.path.join(tmp, "store.json")  # save_to_disk 接收的是文件路径
            s.save_to_disk(fp)
            back = InMemoryDocumentStore.load_from_disk(fp)
            self.assertEqual(back.count_documents(), 3)
            self.assertEqual(back.filter_documents()[0].content, DOCS[0].content)

    def test_store_to_dict_has_no_documents(self):
        s = InMemoryDocumentStore()
        s.write_documents(DOCS)
        d = s.to_dict()
        self.assertNotIn("documents", d)
        self.assertEqual(d["type"], "mini_haystack.document_store.InMemoryDocumentStore")


class TestWriter(unittest.TestCase):
    def test_writer_returns_documents_written(self):
        s = InMemoryDocumentStore()
        res = DocumentWriter(document_store=s).run(documents=DOCS)
        self.assertEqual(res, {"documents_written": 3})
        self.assertEqual(s.count_documents(), 3)

    def test_writer_policy_fail(self):
        s = InMemoryDocumentStore()
        s.write_documents(DOCS)
        with self.assertRaises(DuplicateDocumentError):
            DocumentWriter(document_store=s, policy=DuplicatePolicy.FAIL).run(documents=DOCS[:1])


if __name__ == "__main__":
    unittest.main(verbosity=2)