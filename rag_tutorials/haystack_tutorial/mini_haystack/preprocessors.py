"""mini_haystack/preprocessors.py —— DocumentCleaner + DocumentSplitter。

对齐真实 haystack 3.6.0：
- ``DocumentCleaner``：清洗步骤按固定顺序执行（unicode 归一化 → ascii → 去多余空白 → 去空行 → 去子串 → 去正则 →
  replace_regexes → 去重复子串（mini 省略）→ strip → min_content_length 过滤）；保留原 meta，``keep_id=False`` 时重新
  计算 id（因为 id 是内容的 sha256）；
- ``DocumentSplitter``：按字符/词/句/段落切分，``more_itertools.windowed`` 滑窗拼块，每块 meta 写入
  ``source_id / page_number / split_id / split_idx_start``，有重叠时写 ``_split_overlap``。

mini 的简化：
- 不支持 ``split_by="token"``（需要 tiktoken）与 ``split_by="sentence"``（需要 nltk）；
- ``respect_sentence_boundary``、``remove_repeated_substrings`` 未实现（传 True 抛 ValueError，避免静默错行为）。
"""
from __future__ import annotations

import re
import unicodedata
from copy import deepcopy
from typing import Any

from .component import component
from .datatypes import Document, replace_document
from .errors import ComponentError

_PASSAGE_DELIMITER = re.compile(r"\r?\n\r?\n")
_CHARACTER_SPLIT_BY_MAPPING = {"page": "\f", "period": ".", "word": " ", "line": "\n"}
_VALID_SPLIT_BY = ("page", "passage", "period", "word", "line", "sentence", "token", "function")


def _windowed(elements: list[str], n: int, step: int):
    """more_itertools.windowed 的最小实现：每 step 个元素开一个长度 n 的窗口，尾部不足用 None 补齐。"""
    if step < 1:
        raise ValueError("step must be >= 1")
    i = 0
    total = len(elements)
    while i < total:
        window = elements[i : i + n]
        if len(window) < n:
            window = window + [None] * (n - len(window))
        yield tuple(window)
        i += step


@component
class DocumentCleaner:
    def __init__(
        self,
        remove_empty_lines: bool = True,
        remove_extra_whitespaces: bool = True,
        remove_repeated_substrings: bool = False,
        keep_id: bool = False,
        remove_substrings: list[str] | None = None,
        remove_regex: str | None = None,
        unicode_normalization: str | None = None,
        ascii_only: bool = False,
        strip_whitespaces: bool = False,
        replace_regexes: list[dict[str, str]] | None = None,
        min_content_length: int = 0,
    ) -> None:
        if remove_repeated_substrings:
            raise ValueError("remove_repeated_substrings is not supported in mini DocumentCleaner.")
        if unicode_normalization is not None and unicode_normalization not in ("NFC", "NFD", "NFKC", "NFKD"):
            raise ValueError("Invalid unicode normalization format. Use one of ['NFC', 'NFD', 'NFKC', 'NFKD']")
        if min_content_length < 0:
            raise ValueError("min_content_length must be a non-negative integer.")
        self.remove_empty_lines = remove_empty_lines
        self.remove_extra_whitespaces = remove_extra_whitespaces
        self.remove_repeated_substrings = remove_repeated_substrings
        self.keep_id = keep_id
        self.remove_substrings = remove_substrings
        self.remove_regex = remove_regex
        self.unicode_normalization = unicode_normalization
        self.ascii_only = ascii_only
        self.strip_whitespaces = strip_whitespaces
        self.replace_regexes = replace_regexes
        self.min_content_length = min_content_length

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.preprocessors.DocumentCleaner",
            "init_parameters": {
                "remove_empty_lines": self.remove_empty_lines,
                "remove_extra_whitespaces": self.remove_extra_whitespaces,
                "remove_repeated_substrings": self.remove_repeated_substrings,
                "keep_id": self.keep_id,
                "remove_substrings": self.remove_substrings,
                "remove_regex": self.remove_regex,
                "unicode_normalization": self.unicode_normalization,
                "ascii_only": self.ascii_only,
                "strip_whitespaces": self.strip_whitespaces,
                "replace_regexes": self.replace_regexes,
                "min_content_length": self.min_content_length,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentCleaner":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(documents=list[Document])
    def run(self, documents: list[Document]) -> dict[str, Any]:
        cleaned: list[Document] = []
        for doc in documents:
            if doc.content is None:
                continue
            text = self._clean_content(doc.content)
            if len(text) < self.min_content_length:
                continue
            cleaned.append(
                replace_document(
                    doc,
                    id=doc.id if self.keep_id else "",
                    content=text,
                    meta=deepcopy(doc.meta),
                )
            )
        return {"documents": cleaned}

    def _clean_content(self, text: str) -> str:
        if self.unicode_normalization is not None:
            text = unicodedata.normalize(self.unicode_normalization, text)
        if self.ascii_only:
            text = text.encode("ascii", "ignore").decode("ascii")
        if self.remove_extra_whitespaces:
            text = self._remove_extra_whitespaces(text)
        if self.remove_empty_lines:
            text = self._remove_empty_lines(text)
        if self.remove_substrings:
            for sub in self.remove_substrings:
                text = text.replace(sub, "")
        if self.remove_regex:
            text = re.sub(self.remove_regex, "", text)
        if self.replace_regexes:
            for item in self.replace_regexes:
                if not isinstance(item, dict) or "pattern" not in item or "replacement" not in item:
                    raise ComponentError("replace_regexes items must be dicts with 'pattern' and 'replacement'.")
                text = re.sub(item["pattern"], item["replacement"], text)
        if self.strip_whitespaces:
            text = text.strip()
        return text

    @staticmethod
    def _remove_extra_whitespaces(text: str) -> str:
        # 与真实对齐：按 \f 分段，每段把「连续两个及以上空白」压成一个空格并 strip
        texts = text.split("\f")
        cleaned = [re.sub(r"\s\s+", " ", t).strip() for t in texts]
        return "\f".join(cleaned)

    @staticmethod
    def _remove_empty_lines(text: str) -> str:
        return "\n".join(line for line in text.splitlines() if line.strip())


@component
class DocumentSplitter:
    def __init__(
        self,
        split_by: str = "word",
        split_length: int = 200,
        split_overlap: int = 0,
        split_threshold: int = 0,
        splitting_function: Any = None,
        respect_sentence_boundary: bool = False,
        skip_empty_documents: bool = True,
    ) -> None:
        self.split_by = split_by
        self.split_length = split_length
        self.split_overlap = split_overlap
        self.split_threshold = split_threshold
        self.splitting_function = splitting_function
        self.skip_empty_documents = skip_empty_documents
        self._init_checks(respect_sentence_boundary)

    def _init_checks(self, respect_sentence_boundary: bool) -> None:
        if self.split_by not in _VALID_SPLIT_BY:
            raise ValueError(f"split_by must be one of {list(_VALID_SPLIT_BY)}, got '{self.split_by}'.")
        if self.split_by in ("sentence", "token"):
            raise ValueError(f"split_by='{self.split_by}' is not supported in mini DocumentSplitter (needs optional deps).")
        if respect_sentence_boundary:
            raise ValueError("respect_sentence_boundary is not supported in mini DocumentSplitter.")
        if self.split_by == "function" and self.splitting_function is None:
            raise ValueError("A splitting_function must be provided when split_by is 'function'.")
        if self.split_length <= 0:
            raise ValueError("split_length must be greater than 0.")
        if self.split_overlap < 0:
            raise ValueError("split_overlap must be greater than or equal to 0.")
        if self.split_overlap >= self.split_length:
            raise ValueError("split_overlap must be less than split_length.")
        if self.split_threshold < 0:
            raise ValueError("split_threshold must be greater than or equal to 0.")
        if self.split_threshold >= self.split_length:
            raise ValueError("split_threshold must be less than split_length.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.preprocessors.DocumentSplitter",
            "init_parameters": {
                "split_by": self.split_by,
                "split_length": self.split_length,
                "split_overlap": self.split_overlap,
                "split_threshold": self.split_threshold,
                "skip_empty_documents": self.skip_empty_documents,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentSplitter":
        params = dict(data.get("init_parameters", {}))
        params.pop("splitting_function", None)
        return cls(**params)

    @component.output_types(documents=list[Document])
    def run(self, documents: list[Document]) -> dict[str, Any]:
        if not isinstance(documents, list):
            raise ValueError("DocumentSplitter expects a list of Document objects.")
        split_docs: list[Document] = []
        for doc in documents:
            if doc.content is None:
                raise ValueError(f"Document {doc.id} has no content to split.")
            if doc.content == "" and self.skip_empty_documents:
                continue
            split_docs.extend(self._split_document(doc))
        return {"documents": split_docs}

    def _split_document(self, doc: Document) -> list[Document]:
        if self.split_by == "function":
            return self._split_by_function(doc)
        return self._split_by_character(doc)

    def _split_by_character(self, doc: Document) -> list[Document]:
        content: str = doc.content  # type: ignore[assignment]
        if self.split_by == "passage":
            units: list[str] = []
            start = 0
            for match in _PASSAGE_DELIMITER.finditer(content):
                end = match.end()
                units.append(content[start:end])
                start = end
            units.append(content[start:])
        else:
            split_at = _CHARACTER_SPLIT_BY_MAPPING[self.split_by]
            units = content.split(split_at)
            for i in range(len(units) - 1):
                units[i] += split_at
        text_splits, splits_pages, splits_start_idxs = self._concatenate_units(
            units, self.split_length, self.split_overlap, self.split_threshold
        )
        metadata = deepcopy(doc.meta)
        metadata["source_id"] = doc.id
        return self._create_docs_from_splits(text_splits, splits_pages, splits_start_idxs, metadata)

    def _split_by_function(self, doc: Document) -> list[Document]:
        splits = self.splitting_function(doc.content)  # type: ignore[union-attr]
        content: str = doc.content  # type: ignore[assignment]
        text_splits: list[str] = []
        splits_pages: list[int] = []
        splits_start_idxs: list[int] = []
        cur_start_idx = 0
        cur_page = 1
        prev_start_idx = 0
        for split in splits:
            if self.skip_empty_documents and len(split) == 0:
                continue
            found_idx = content.find(split, cur_start_idx)
            if found_idx == -1 and text_splits:
                found_idx = content.find(split, prev_start_idx + 1)
            if found_idx != -1:
                cur_start_idx = found_idx
                cur_page = 1 + content.count("\f", 0, found_idx)
            text_splits.append(split)
            splits_start_idxs.append(cur_start_idx)
            splits_pages.append(cur_page)
            prev_start_idx = cur_start_idx
            cur_start_idx += len(split)
            if found_idx == -1:
                cur_page += split.count("\f")
        metadata = deepcopy(doc.meta)
        metadata["source_id"] = doc.id
        return self._create_docs_from_splits(text_splits, splits_pages, splits_start_idxs, metadata)

    def _concatenate_units(
        self, elements: list[str], split_length: int, split_overlap: int, split_threshold: int
    ) -> tuple[list[str], list[int], list[int]]:
        step = split_length - split_overlap
        text_splits: list[str] = []
        splits_pages: list[int] = []
        splits_start_idxs: list[int] = []
        cur_start_idx = 0
        cur_page = 1
        covered_unit_count = 0
        for seg_index, seg in enumerate(_windowed(elements, n=split_length, step=step)):
            current_units = [unit for unit in seg if unit is not None]
            txt = "".join(current_units)
            new_units = current_units[max(0, covered_unit_count - seg_index * step) :]
            if split_overlap > 0 and text_splits and not "".join(new_units):
                continue
            covered_unit_count = max(covered_unit_count, seg_index * step + len(current_units))
            if len(current_units) < split_threshold and text_splits:
                text_splits[-1] += "".join(current_units[split_overlap:])
            elif not self.skip_empty_documents or len(txt) > 0:
                text_splits.append(txt)
                splits_pages.append(cur_page)
                splits_start_idxs.append(cur_start_idx)
            processed_units = current_units[: split_length - split_overlap]
            cur_start_idx += len("".join(processed_units))
            if self.split_by == "page":
                num_page_breaks = len(processed_units)
            else:
                num_page_breaks = sum(u.count("\f") for u in processed_units)
            cur_page += num_page_breaks
        return text_splits, splits_pages, splits_start_idxs

    def _create_docs_from_splits(
        self, text_splits: list[str], splits_pages: list[int], splits_start_idxs: list[int], meta: dict[str, Any]
    ) -> list[Document]:
        documents: list[Document] = []
        for i, (txt, split_idx) in enumerate(zip(text_splits, splits_start_idxs)):
            copied_meta = deepcopy(meta)
            copied_meta["page_number"] = splits_pages[i] + (len(txt) - len(txt.lstrip("\f")))
            copied_meta["split_id"] = i
            copied_meta["split_idx_start"] = split_idx
            doc = Document(content=txt, meta=copied_meta)
            documents.append(doc)
            if self.split_overlap <= 0:
                continue
            doc.meta["_split_overlap"] = []
            if i == 0:
                continue
            doc_start_idx = splits_start_idxs[i]
            previous_doc = documents[i - 1]
            previous_doc_start_idx = splits_start_idxs[i - 1]
            self._add_split_overlap_information(doc, doc_start_idx, previous_doc, previous_doc_start_idx)
        return documents

    @staticmethod
    def _add_split_overlap_information(
        current_doc: Document, current_doc_start_idx: int, previous_doc: Document, previous_doc_start_idx: int
    ) -> None:
        overlapping_range = (current_doc_start_idx - previous_doc_start_idx, len(previous_doc.content))  # type: ignore[arg-type]
        if overlapping_range[0] < overlapping_range[1]:
            overlapping_str = previous_doc.content[overlapping_range[0] : overlapping_range[1]]  # type: ignore[index]
            if current_doc.content.startswith(overlapping_str):  # type: ignore[arg-type]
                current_doc.meta["_split_overlap"].append({"doc_id": previous_doc.id, "range": overlapping_range})
                prev_range = (0, overlapping_range[1] - overlapping_range[0])
                previous_doc.meta["_split_overlap"].append({"doc_id": current_doc.id, "range": prev_range})