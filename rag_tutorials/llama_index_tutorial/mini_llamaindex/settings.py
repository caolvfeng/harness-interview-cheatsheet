"""组成 3 · 全局依赖注入（Settings 单例）。

对应真实源码：``llama-index-core/llama_index/core/settings.py``（``_Settings`` / 全局单例 ``Settings``）。

mini 版说明：
- 真实 ``Settings`` 是 dataclass，带 ``ServiceContext`` 兼容壳、callback_manager、
  prompt_helper 等一整套惰性解析；本模块只保留 llm / embed_model / node_parser /
  transformations / chunk_size / chunk_overlap 六个字段与三个 resolve 方法。
- 真实侧未配置时会 ``resolve_llm("default")`` 落到 OpenAI；mini 不内置任何模型，
  未配置即抛 ``ValueError``，强制显式注入离线模型。
"""
from __future__ import annotations

from .embeddings import BaseEmbedding
from .llms import LLM
from .splitters import SentenceSplitter


class _Settings:
    """全局配置（教学内核内单例）。"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """恢复默认空配置（真实：构造时的惰性初值口径）。"""
        self.llm: LLM | None = None
        self.embed_model: BaseEmbedding | None = None
        self.node_parser: object | None = None
        self.transformations: list | None = None
        self.chunk_size = 1024
        self.chunk_overlap = 20

    def resolve_llm(self) -> LLM:
        if self.llm is None:
            raise ValueError("mini 不内置任何模型：请先设置 Settings.llm")
        return self.llm

    def resolve_embed_model(self) -> BaseEmbedding:
        if self.embed_model is None:
            raise ValueError("mini 不内置任何模型：请先设置 Settings.embed_model")
        return self.embed_model

    def resolve_node_parser(self) -> SentenceSplitter:
        """未显式配置节点解析器时，返回默认 ``SentenceSplitter``。"""
        if self.node_parser is None:
            return SentenceSplitter(
                chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap
            )
        return self.node_parser


# 全局单例（真实：settings.py 末尾 ``Settings = _Settings()``）
Settings = _Settings()
