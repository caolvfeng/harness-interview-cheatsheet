#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_04_readers.py —— 第 4 章 加载器：Reader 契约与 SimpleDirectoryReader

对应章节：第 4 章（BaseReader.load_data / SimpleDirectoryReader / StringIterableReader）
真实源码：llama-index-core/llama_index/core/readers/（file/simple_directory_reader.py、string_iterable.py）
mini 模块：mini_llamaindex/readers.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_04_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, fresh_dir  # noqa: E402

from llama_index.core.readers import SimpleDirectoryReader as RealDirReader  # noqa: E402
from llama_index.core.readers import StringIterableReader as RealStringReader  # noqa: E402

from mini_llamaindex import (  # noqa: E402
    SimpleDirectoryReader as MiniDirReader,
    StringIterableReader as MiniStringReader,
)


def _write_workspace() -> Path:
    d = fresh_dir("demo_04")
    (d / "a.txt").write_text("A 类文本：线束成本说明，铜价按季度跟踪。", encoding="utf-8")
    (d / "b.md").write_text("# B 类材料说明\n铝合金冲压件比钢板件轻 30% 左右。", encoding="utf-8")
    (d / "skip.log").write_text("日志文件：默认不应被读取。", encoding="utf-8")
    return d


def _dump_docs(label, docs):
    kv(f"{label} doc 数", len(docs))
    for doc in docs:
        kv(f"{label} file_name", doc.metadata.get("file_name"))
        kv(f"{label} file_path", doc.metadata.get("file_path"))
        kv(f"{label} doc_id", doc.doc_id if hasattr(doc, "doc_id") else doc.node_id)


def main() -> None:
    section("1. SimpleDirectoryReader：目录加载（filename_as_id=True）")
    ws = _write_workspace()

    real_reader = RealDirReader(input_dir=str(ws), required_exts=[".txt", ".md"], filename_as_id=True)
    real_docs = real_reader.load_data()
    _dump_docs("真实侧", real_docs)

    mini_reader = MiniDirReader(input_dir=str(ws), required_exts=[".txt", ".md"], filename_as_id=True)
    mini_docs = mini_reader.load_data()
    _dump_docs("mini 侧", mini_docs)

    section("2. StringIterableReader：字符串列表 → Document")
    real_string = RealStringReader()
    try:
        real_string.load_data(["第一段字符串", "第二段字符串"], doc_ids=["s1", "s2"])
        kv("真实侧 doc_ids 参数被接受", True)
    except TypeError as e:
        kv("真实侧 doc_ids 参数异常类型", type(e).__name__)
    real_str_docs = real_string.load_data(["第一段字符串", "第二段字符串"])
    kv("真实侧字符串 doc 数", len(real_str_docs))
    kv("真实侧 doc_id 长度", len(real_str_docs[0].doc_id))

    mini_string = MiniStringReader()
    mini_str_docs = mini_string.load_data(["第一段字符串", "第二段字符串"], doc_ids=["s1", "s2"])
    kv("mini 侧字符串 doc 数", len(mini_str_docs))
    kv("mini 侧 doc_ids", [d.node_id for d in mini_str_docs])

    section("3. filename_as_id=False：doc_id 为 uuid")
    real_uuid = RealDirReader(input_dir=str(ws), required_exts=[".txt", ".md"], filename_as_id=False).load_data()
    mini_uuid = MiniDirReader(input_dir=str(ws), required_exts=[".txt", ".md"], filename_as_id=False).load_data()
    kv("真实侧 doc_id 长度", len(real_uuid[0].doc_id))
    kv("mini 侧 doc_id 长度", len(mini_uuid[0].node_id))

    section("4. 对照小结")
    real_names = sorted(d.metadata.get("file_name") for d in real_docs)
    mini_names = sorted(d.metadata.get("file_name") for d in mini_docs)
    same_count = len(real_docs) == len(mini_docs) == 2
    same_names = real_names == mini_names == ["a.txt", "b.md"]
    same_uuid_len = len(real_uuid[0].doc_id) == len(mini_uuid[0].node_id) == 36
    kv("断言1：目录加载 doc 数两侧一致（=2，skip.log 被跳过）", same_count)
    kv("断言2：file_name 集合两侧一致", same_names)
    kv("断言3：filename_as_id=False 时两侧 doc_id 都是 36 位 uuid", same_uuid_len)
    kv(
        "已知差异",
        "真实 metadata.file_path 是绝对路径，mini 为相对 input_dir 的 posix 路径；"
        "真实 StringIterableReader.load_data 只接受 texts（无 doc_ids 形参，传 doc_ids 抛 TypeError），"
        "mini 支持 doc_ids 关键字；真实 SimpleDirectoryReader 支持几十种扩展名与文件解析器工厂，mini 只读 .txt/.md。",
    )


if __name__ == "__main__":
    main()
