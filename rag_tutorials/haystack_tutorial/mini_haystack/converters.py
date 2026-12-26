"""mini_haystack/converters.py —— 转换器（TextFileToDocument）。

对齐真实 haystack 3.6.0 的 ``haystack.components.converters.txt.TextFileToDocument``：
- 输入 ``sources: list[str | Path]``，输出 ``{"documents": [Document, ...]}``；
- ``encoding="utf-8-sig"`` 读文件（自动吞掉 BOM）；``error_mode="strict"|"ignore"|"replace"``（mini 省略，
  固定按 encoding 解码，解码失败直接抛异常）；
- ``store_full_path=False``（默认）时 ``meta["file_path"]`` 只存 **basename**，为 True 存完整路径；
- 传入的 ``meta`` 会与文件 meta 合并（文档级 meta 优先覆盖？真实侧是 ``{**meta, **file_meta}`` 形式的合并）。

mini 的简化：只实现 ``TextFileToDocument``；``ByteStream`` 输入、``HTMLToDocument``（依赖 trafilatura）、
``MarkdownToDocument``（依赖 markdown-it-py）不在 mini 范围内。
"""
from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Union

from .component import component
from .datatypes import Document


@component
class TextFileToDocument:
    """把文本文件转成 Document。"""

    def __init__(self, encoding: str = "utf-8-sig", store_full_path: bool = False) -> None:
        self.encoding = encoding
        self.store_full_path = store_full_path

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.converters.TextFileToDocument",
            "init_parameters": {"encoding": self.encoding, "store_full_path": self.store_full_path},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TextFileToDocument":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(documents=list[Document])
    def run(self, sources: list[Union[str, Path]], meta: dict[str, Any] | list[dict[str, Any]] | None = None) -> dict[str, Any]:
        documents: list[Document] = []
        for i, source in enumerate(sources):
            path = Path(source)
            if not path.exists():
                raise FileNotFoundError(f"File {path} does not exist.")
            if path.is_dir():
                raise IsADirectoryError(f"Path {path} is a directory, not a file.")
            with open(path, "r", encoding=self.encoding) as f:
                text = f.read()
            file_meta: dict[str, Any] = {"file_path": str(path) if self.store_full_path else os.path.basename(path)}
            merged_meta = deepcopy(file_meta)
            if isinstance(meta, list) and i < len(meta) and isinstance(meta[i], dict):
                merged_meta.update(meta[i])
            elif isinstance(meta, dict):
                merged_meta.update(meta)
            documents.append(Document(content=text, meta=merged_meta))
        return {"documents": documents}