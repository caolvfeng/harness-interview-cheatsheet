"""组成 2 · 加载器（Reader 契约与目录/字符串读取）。

对应真实源码：
- ``llama-index-core/llama_index/core/readers/base.py``（``BaseReader``）；
- ``llama-index-core/llama_index/core/readers/string_iterable.py``（``StringIterableReader``）；
- ``llama-index-core/llama_index/core/readers/file/simple_directory_reader.py``（``SimpleDirectoryReader``）。

mini 版说明：
- 真实 ``SimpleDirectoryReader`` 支持几十种扩展名与文件解析器工厂（``file_extractor``），
  本模块只读 ``.txt`` / ``.md`` 纯文本；``file_extractor`` 参数保留占位但不生效。
- 真实 ``Document`` 的 ``doc_id`` / ``doc_metadata`` 在 mini 统一复用 ``node_id`` / ``metadata``。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Sequence

from .schema import Document

# mini 默认识别的纯文本扩展名（真实口径更宽，见模块 docstring）。
_DEFAULT_EXTS = {".txt", ".md"}


class BaseReader:
    """Reader 抽象基类（真实：``readers/base.py`` 同名类）。"""

    def load_data(self, **kwargs) -> list[Document]:
        raise NotImplementedError


class StringIterableReader(BaseReader):
    """把字符串列表逐个变成 ``Document``（真实：``readers/string_iterable.py`` 同名类）。"""

    def load_data(self, texts: list[str], **kwargs) -> list[Document]:
        doc_ids: Optional[Sequence[str]] = kwargs.get("doc_ids")
        documents: list[Document] = []
        for index, text in enumerate(texts):
            node_id = str(doc_ids[index]) if doc_ids and index < len(doc_ids) else None
            documents.append(Document(text=text, node_id=node_id))
        return documents


class SimpleDirectoryReader(BaseReader):
    """读取目录下纯文本文件，每个文件一个 ``Document``（真实：同名类）。"""

    def __init__(
        self,
        input_dir: str | Path,
        *,
        required_exts: Optional[Sequence[str]] = None,
        filename_as_id: bool = False,
        recursive: bool = False,
        exclude: Optional[Sequence[str]] = None,
        file_extractor: object = None,
    ) -> None:
        self.input_dir = Path(input_dir)
        self.required_exts = set(required_exts) if required_exts else set(_DEFAULT_EXTS)
        self.filename_as_id = filename_as_id
        self.recursive = recursive
        self.exclude = set(exclude) if exclude else set()
        # mini 版简化：真实 file_extractor 是扩展名→解析器工厂的映射，mini 不接入解析器。
        self.file_extractor = file_extractor

    def _iter_files(self) -> list[Path]:
        if not self.input_dir.is_dir():
            return []
        iterator = self.input_dir.rglob("*") if self.recursive else self.input_dir.iterdir()
        files: list[Path] = []
        for path in iterator:
            if not path.is_file():
                continue
            if path.name in self.exclude:
                continue
            if path.suffix.lower() not in self.required_exts:
                continue
            files.append(path)
        return files

    def load_data(self) -> list[Document]:
        documents: list[Document] = []
        base = self.input_dir
        files = self._iter_files()
        # 结果按文件相对路径排序（确定性，不依赖文件系统遍历顺序）。
        files.sort(key=lambda p: p.relative_to(base).as_posix())

        for path in files:
            text = path.read_text(encoding="utf-8")
            # 换行统一为 "\n"（真实：按 encoding 解码，errors 策略 mini 固定为严格 utf-8）。
            text = text.replace("\r\n", "\n").replace("\r", "\n")

            rel_posix = path.relative_to(base).as_posix()
            metadata = {
                "file_path": rel_posix,
                "file_name": path.name,
            }
            node_id = os.path.abspath(path) if self.filename_as_id else None
            documents.append(Document(text=text, node_id=node_id, metadata=metadata))

        return documents
