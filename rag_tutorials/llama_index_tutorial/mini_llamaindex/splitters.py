"""组成 2 · 节点切分（SentenceSplitter / 句子窗口 / 层级解析）。

对应真实源码：
- ``llama-index-core/llama_index/core/node_parser/interface.py``（``NodeParser`` /
  ``TransformComponent`` 轨道）；
- ``llama-index-core/llama_index/core/node_parser/text/sentence.py``（``SentenceSplitter``）；
- ``llama-index-core/llama_index/core/node_parser/text/sentence_window.py``（``SentenceWindowNodeParser``）；
- ``llama-index-core/llama_index/core/node_parser/relational/hierarchical.py``（``HierarchicalNodeParser`` /
  ``get_leaf_nodes``）。

mini 版说明：
- 真实 ``SentenceSplitter`` 用 nltk punkt 句子分词器 + 多级回退（段落分隔 / 正则 / 空格 / 字符）；
  本模块按 mini 契约只按 ``。！？.!?`` 与换行切句，token 计数复用 ``llms.tokenize``。
- 真实节点解析器带 callback_manager / ``id_func`` / ``include_metadata`` 等参数；mini 省略。
"""
from __future__ import annotations

import re
from typing import Optional

from .llms import tokenize, count_tokens  # noqa: F401  # 契约：从 llms 复用
from .schema import (
    Document,
    NodeRelationship,
    RelatedNodeInfo,
    TextNode,
)

# 句子边界：中文/英文句读标点 + 换行；保留标点在句末。
_SENTENCE_BOUNDARY = re.compile(r"(?<=[。！？.!?\n])")
# 与 llms.tokenize 同一正则，用于定位 token 字符区间（硬切时保留原文）。
_TOKEN = re.compile(r"[a-z0-9_]+|[一-鿿]")


def _split_sentences(text: str) -> list[str]:
    """按句读边界切句，标点保留在句末；空段过滤。"""
    parts = _SENTENCE_BOUNDARY.split(text)
    return [p for p in parts if p]


def _token_spans(text: str) -> list[tuple[int, int]]:
    """返回每个 token 在原文中的字符区间 ``(start, end)``（位置不随小写化改变）。"""
    return [(m.start(), m.end()) for m in _TOKEN.finditer(text.lower())]


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """把文本切成不超过 ``chunk_size`` 个 token 的块，相邻块按 ``chunk_overlap`` 个 token 重叠。

    流程：先切句 → 逐句累加 token 数，超 ``chunk_size`` 闭一块；单句超长则按 token 硬切；
    相邻块把上一块尾部 ``chunk_overlap`` 个 token 的原文子串带到下一块开头；最后去首尾空白、丢弃空块。
    """
    if text == "":
        return []

    packed: list[str] = []
    for sentence in _split_sentences(text):
        spans = _token_spans(sentence)
        if len(spans) > chunk_size:
            # 单句超长：按 token 区间硬切成若干片，切片仍取原文子串，不丢字符。
            for i in range(0, len(spans), chunk_size):
                group = spans[i : i + chunk_size]
                packed.append(sentence[group[0][0] : group[-1][1]])
        else:
            packed.append(sentence)

    if not packed:
        return []

    # 先按句合并成块（块长不超过 chunk_size）。
    blocks: list[list[tuple[str, int]]] = []
    cur: list[tuple[str, int]] = []
    cur_len = 0
    for piece in packed:
        size = len(_token_spans(piece))
        if cur and cur_len + size > chunk_size:
            blocks.append(cur)
            cur = []
            cur_len = 0
        # 新块装不下当前句时，先把已有内容从头部让出（对齐真实 close/pop 口径）。
        while cur and cur_len + size > chunk_size:
            _, length = cur.pop(0)
            cur_len -= length
        cur.append((piece, size))
        cur_len += size
    if cur:
        blocks.append(cur)

    blocks_text = ["".join(t for t, _ in block) for block in blocks]

    # token 级重叠：相邻块带上一块尾部 chunk_overlap 个 token 的原文子串。
    if chunk_overlap > 0 and len(blocks_text) > 1:
        overlapped: list[str] = [blocks_text[0]]
        for prev_text, cur_text in zip(blocks_text, blocks_text[1:]):
            prev_spans = _token_spans(prev_text)
            tail = (
                prev_spans[-chunk_overlap:]
                if len(prev_spans) >= chunk_overlap
                else prev_spans
            )
            overlap_sub = prev_text[tail[0][0] : tail[-1][1]]
            # 重叠部分 + 当前句装不下 chunk_size 时，放弃本次重叠（真实：新块至少留一个单元）。
            if len(_token_spans(overlap_sub)) + len(_token_spans(cur_text)) <= chunk_size:
                overlapped.append(overlap_sub + cur_text)
            else:
                overlapped.append(cur_text)
        blocks_text = overlapped

    return [chunk.strip() for chunk in blocks_text if chunk.strip()]


class _Transform:
    """节点解析器共享轨道：``transform`` 即调用 ``get_nodes_from_documents``（Pipeline 入口）。

    真实：``node_parser/interface.py`` 的 ``TransformComponent.__call__``。
    """

    def get_nodes_from_documents(
        self, documents: list[Document], show_progress: bool = False
    ) -> list[TextNode]:
        raise NotImplementedError

    def transform(self, nodes: list) -> list[TextNode]:
        """逐个输入（Document / TextNode）走 ``get_nodes_from_documents``。"""
        return self.get_nodes_from_documents(list(nodes))


class SentenceSplitter(_Transform):
    """按句子偏好切块的节点解析器（真实：``text/sentence.py`` 同名类）。"""

    def __init__(self, chunk_size: int = 1024, chunk_overlap: int = 20) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> list[str]:
        return split_text(text, self.chunk_size, self.chunk_overlap)

    def get_nodes_from_documents(
        self, documents: list[Document], show_progress: bool = False
    ) -> list[TextNode]:
        nodes: list[TextNode] = []
        for doc in documents:
            doc_info = doc.as_related_node_info()
            prev: Optional[TextNode] = None
            for piece in self.split_text(doc.text):
                node = TextNode(text=piece, metadata=dict(doc.metadata))
                node.relationships[NodeRelationship.SOURCE] = doc_info
                if prev is not None:
                    node.relationships[NodeRelationship.PREVIOUS] = prev.as_related_node_info()
                    prev.relationships[NodeRelationship.NEXT] = node.as_related_node_info()
                nodes.append(node)
                prev = node
        return nodes


class SentenceWindowNodeParser(_Transform):
    """句子窗口解析：每句一个节点，窗口句段写进 metadata（真实：``text/sentence_window.py``）。"""

    def __init__(
        self,
        window_size: int = 3,
        window_metadata_key: str = "window",
        original_text_metadata_key: str = "original_text",
    ) -> None:
        self.window_size = window_size
        self.window_metadata_key = window_metadata_key
        self.original_text_metadata_key = original_text_metadata_key

    def get_nodes_from_documents(
        self, documents: list[Document], show_progress: bool = False
    ) -> list[TextNode]:
        nodes: list[TextNode] = []
        for doc in documents:
            sentences = _split_sentences(doc.text)
            doc_info = doc.as_related_node_info()
            prev: Optional[TextNode] = None
            for index, sentence in enumerate(sentences):
                window = sentences[
                    max(0, index - self.window_size) : min(
                        index + self.window_size + 1, len(sentences)
                    )
                ]
                metadata = dict(doc.metadata)
                metadata[self.original_text_metadata_key] = sentence
                metadata[self.window_metadata_key] = " ".join(window)

                node = TextNode(text=sentence, metadata=metadata)
                node.relationships[NodeRelationship.SOURCE] = doc_info
                if prev is not None:
                    node.relationships[NodeRelationship.PREVIOUS] = prev.as_related_node_info()
                    prev.relationships[NodeRelationship.NEXT] = node.as_related_node_info()
                nodes.append(node)
                prev = node
        return nodes


class HierarchicalNodeParser(_Transform):
    """层级解析：按多级 chunk_size 递归切块，父子节点挂 PARENT/CHILD 关系（真实：``relational/hierarchical.py``）。"""

    def __init__(self, chunk_sizes: list[int] | tuple[int, ...] = (512, 128)) -> None:
        self.chunk_sizes = list(chunk_sizes)

    def _add_parent_child(self, parent: TextNode, child: TextNode) -> None:
        children = parent.relationships.get(NodeRelationship.CHILD)
        child_list = list(children) if children else []
        child_list.append(child.as_related_node_info())
        parent.relationships[NodeRelationship.CHILD] = child_list
        child.relationships[NodeRelationship.PARENT] = parent.as_related_node_info()

    def _recurse(self, parents: list[TextNode], level: int) -> list[TextNode]:
        parser = SentenceSplitter(
            chunk_size=self.chunk_sizes[level], chunk_overlap=20
        )
        sub_nodes = parser.get_nodes_from_documents(parents)

        out: list[TextNode] = []
        for node in sub_nodes:
            node.metadata["level"] = level
            if level > 0:
                for parent in parents:
                    self._add_parent_child(parent, node)

            if level < len(self.chunk_sizes) - 1:
                children = self._recurse([node], level + 1)
                out.append(node)
                out.extend(children)
            else:
                node.metadata["chunk_size"] = self.chunk_sizes[-1]
                out.append(node)
        return out

    def get_nodes_from_documents(
        self, documents: list[Document], show_progress: bool = False
    ) -> list[TextNode]:
        return self._recurse(list(documents), level=0)


def get_leaf_nodes(nodes: list[TextNode]) -> list[TextNode]:
    """叶子节点：没有 CHILD 关系的节点（真实：``relational/hierarchical.py`` 同名函数）。"""
    return [
        node for node in nodes if NodeRelationship.CHILD not in node.relationships
    ]
