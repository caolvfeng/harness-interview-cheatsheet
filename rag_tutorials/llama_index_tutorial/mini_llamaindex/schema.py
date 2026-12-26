"""组成 1 · 数据基元 Schema（Document / Node / 血缘关系 / 检索结果 / 查询包）。

对应真实源码：``llama-index-core/llama_index/core/schema.py``。

mini 版说明：
- 真实侧 ``BaseNode`` 继承 pydantic ``BaseComponent``，字段经 ``Field`` 校验；
  本模块只用标准库 ``dataclass`` / 普通 ``__init__`` 复刻字段级契约。
- 真实 ``NodeRelationship`` 用 ``auto()`` 取整数序号；本模块按 mini_api.md 契约
  使用字符串枚举值 ``"1".."5"``，保证序列化后确定性可比对。
- 真实侧 ``hash`` 是 pydantic ``property``；本模块按契约暴露为普通方法 ``hash()``。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional
from uuid import uuid4


# ───────────────────────────── 血缘关系 ─────────────────────────────


class NodeRelationship(str, Enum):
    """节点之间的血缘关系（真实：``schema.py`` 中同名枚举）。

    SOURCE：源文档；PREVIOUS/NEXT：同文档内前后相邻节点；
    PARENT：父节点；CHILD：子节点（可一对多）。
    """

    SOURCE = "1"
    PREVIOUS = "2"
    NEXT = "3"
    PARENT = "4"
    CHILD = "5"


@dataclass
class RelatedNodeInfo:
    """一条指向其它节点的血缘信息（真实：``schema.py`` 同名 dataclass）。"""

    node_id: str
    node_type: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    hash: Optional[str] = None


@dataclass
class NodeWithScore:
    """检索结果：节点 + 相似度分数（真实：``schema.py`` 同名 dataclass）。

    对齐真实：暴露 ``node_id`` 快捷属性（代理到 ``self.node.node_id``）、
    ``get_content`` / ``get_score`` 等小工具。
    """

    node: "BaseNode"
    score: Optional[float] = None

    @property
    def node_id(self) -> str:
        """快捷访问节点 id（真实 NodeWithScore 的同名 property）。"""
        return self.node.node_id

    def get_content(self, metadata_mode: str = "none") -> str:
        return self.node.get_content(metadata_mode)

    def get_score(self, raise_error: bool = False) -> float:
        if self.score is None and raise_error:
            raise ValueError("score not set")
        return float(self.score or 0.0)


@dataclass
class QueryBundle:
    """一次查询的载体：查询文本、可选的扩展查询串、可选的预计算向量。

    真实：``schema.py`` 中 ``QueryBundle``（另有 ``custom_embedding_strs`` 等字段，mini 不收录）。
    """

    query_str: str
    embedding_strs: list[str] = field(default_factory=list)
    embedding: Optional[list[float]] = None

    def __post_init__(self) -> None:
        # 契约：embedding_strs 为空时默认 [query_str]
        if not self.embedding_strs:
            self.embedding_strs = [self.query_str]


# ───────────────────────────── 节点基元 ─────────────────────────────


class BaseNode:
    """可检索节点的抽象基类（真实：``schema.py`` 中同名类）。

    字段契约（与真实对齐）：
    - ``node_id``：缺省 ``uuid4``；``text``：节点正文；``metadata``：扁平元数据；
    - ``relationships``：血缘映射；``excluded_embed/llm_metadata_keys``：
      参与 embedding / LLM prompt 时需要剔除的 metadata 键。
    """

    def __init__(
        self,
        *,
        node_id: Optional[str] = None,
        doc_id: Optional[str] = None,
        text: str = "",
        metadata: Optional[dict] = None,
        relationships: Optional[dict] = None,
        excluded_embed_metadata_keys: Optional[list[str]] = None,
        excluded_llm_metadata_keys: Optional[list[str]] = None,
    ) -> None:
        # 对齐真实 Document：``doc_id`` 是 ``node_id`` 的别名，两者可任传其一
        self.node_id = node_id or doc_id or str(uuid4())
        self.text = text
        self.metadata = dict(metadata or {})
        self.relationships: dict[NodeRelationship, RelatedNodeInfo] = dict(
            relationships or {}
        )
        self.excluded_embed_metadata_keys = list(excluded_embed_metadata_keys or [])
        self.excluded_llm_metadata_keys = list(excluded_llm_metadata_keys or [])

    @property
    def doc_id(self) -> str:
        """文档 id 别名（真实 Document.doc_id == node_id）。"""
        return self.node_id

    @classmethod
    def class_name(cls) -> str:
        """返回类型名，用于序列化 ``class_name`` 与 ``RelatedNodeInfo.node_type``。"""
        return "BaseNode"

    # ── 关系快捷属性（真实：schema.py 中同名 property） ──

    @property
    def source_node(self) -> Optional[RelatedNodeInfo]:
        return self.relationships.get(NodeRelationship.SOURCE)

    @property
    def ref_doc_id(self) -> Optional[str]:
        """源文档 id：没有 SOURCE 关系时返回 None。"""
        source = self.source_node
        return source.node_id if source is not None else None

    @property
    def prev_node(self) -> Optional[RelatedNodeInfo]:
        return self.relationships.get(NodeRelationship.PREVIOUS)

    @property
    def next_node(self) -> Optional[RelatedNodeInfo]:
        return self.relationships.get(NodeRelationship.NEXT)

    @property
    def parent_node(self) -> Optional[RelatedNodeInfo]:
        return self.relationships.get(NodeRelationship.PARENT)

    @property
    def child_nodes(self) -> list[RelatedNodeInfo]:
        children = self.relationships.get(NodeRelationship.CHILD)
        return list(children) if children else []

    # ── metadata 与内容 ──

    def get_metadata_str(self, mode: str = "all") -> str:
        """把 metadata 拼成 ``"k: v"`` 串，字段间用 ``", "`` 连接。

        mode:
        - ``"all"``：全部 metadata；
        - ``"embed"``：剔除 ``excluded_embed_metadata_keys``；
        - ``"llm"``：剔除 ``excluded_llm_metadata_keys``；
        - ``"none"``：返回空串。
        """
        if mode == "none":
            return ""

        usable = set(self.metadata.keys())
        if mode == "llm":
            usable -= set(self.excluded_llm_metadata_keys)
        elif mode == "embed":
            usable -= set(self.excluded_embed_metadata_keys)

        return ", ".join(
            f"{key}: {self.metadata[key]}" for key in self.metadata if key in usable
        )

    def get_content(self, metadata_mode: str = "all") -> str:
        """节点对外的完整文本。

        ``metadata_mode == "none"`` 时只返回 ``text``；否则元数据非空时返回
        ``f"{metadata_str}\\n\\n{text}"``，元数据为空时仍只返回 ``text``。
        """
        if metadata_mode == "none":
            return self.text
        metadata_str = self.get_metadata_str(mode=metadata_mode)
        if not metadata_str.strip():
            return self.text
        return f"{metadata_str}\n\n{self.text}"

    def as_related_node_info(self) -> RelatedNodeInfo:
        """把自身压缩成一条血缘信息（真实：同名方法）。"""
        return RelatedNodeInfo(
            node_id=self.node_id,
            node_type=self.class_name(),
            metadata=dict(self.metadata),
            hash=self.hash(),
        )

    def hash(self) -> str:
        """内容哈希：仅对 ``self.text`` 求 md5（与真实 ``BaseNode.hash`` 口径一致）。"""
        return hashlib.md5(self.text.encode("utf-8")).hexdigest()

    # ── 序列化 ──

    def to_dict(self) -> dict:
        """序列化为可 JSON 化的 dict（真实：``model_dump`` 的精简口径）。"""
        return {
            "class_name": self.class_name(),
            "node_id": self.node_id,
            "text": self.text,
            "metadata": dict(self.metadata),
            "relationships": {
                rel.value: asdict(info) for rel, info in self.relationships.items()
            },
            "excluded_embed_metadata_keys": list(self.excluded_embed_metadata_keys),
            "excluded_llm_metadata_keys": list(self.excluded_llm_metadata_keys),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BaseNode":
        """按 ``class_name`` 选回子类，反序列化一个节点。"""
        class_name = data.get("class_name", "BaseNode")
        target = _CLASS_MAP.get(class_name, BaseNode)

        relationships: dict[NodeRelationship, RelatedNodeInfo] = {}
        for rel_value, info in (data.get("relationships") or {}).items():
            relationships[NodeRelationship(rel_value)] = RelatedNodeInfo(**info)

        return target(
            node_id=data.get("node_id"),
            text=data.get("text", ""),
            metadata=data.get("metadata"),
            relationships=relationships,
            excluded_embed_metadata_keys=data.get("excluded_embed_metadata_keys"),
            excluded_llm_metadata_keys=data.get("excluded_llm_metadata_keys"),
        )


class TextNode(BaseNode):
    """纯文本节点（真实：``schema.py`` 中 ``TextNode``）。"""

    @classmethod
    def class_name(cls) -> str:
        return "TextNode"


class Node(TextNode):
    """通用节点（真实：``schema.py`` 中 ``Node``，继承自 ``TextNode``）。"""

    @classmethod
    def class_name(cls) -> str:
        return "Node"


class Document(Node):
    """源文档节点（真实：``schema.py`` 中 ``Document``）。

    mini 版简化：真实侧 ``Document`` 携带 ``doc_id`` / ``doc_metadata`` 等独立字段，
    本模块统一复用 ``node_id`` 与 ``metadata``。
    """

    @classmethod
    def class_name(cls) -> str:
        return "Document"


_CLASS_MAP: dict[str, type[BaseNode]] = {
    "BaseNode": BaseNode,
    "TextNode": TextNode,
    "Node": Node,
    "Document": Document,
}
