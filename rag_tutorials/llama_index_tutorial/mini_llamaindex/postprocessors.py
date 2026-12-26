"""postprocessors.py —— RAG 组成 8（检索后处理 / 重排序）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/postprocessor/types.py            —— BaseNodePostprocessor 契约
- llama_index/core/postprocessor/node.py            —— SimilarityPostprocessor / KeywordNodePostprocessor
- llama_index/core/postprocessor/metadata_replacement.py —— MetadataReplacementPostProcessor
- llama_index/core/postprocessor/llm_rerank.py      —— LLMRerank

mini 版简化：
- 真实后处理器可挂 CallbackManager / 异步 / 批量，mini 版全部同步；
- LLMRerank 真实版用 LLM 结构化选择 + 候选压缩，mini 版直接正则解析序号；
- 类名对齐真实：MetadataReplacementPostProcessor（大写 P）。
"""
from __future__ import annotations

import re
from typing import Any, Optional

from .llms import LLM
from .schema import NodeWithScore, TextNode


class BaseNodePostprocessor:
    """后处理器基类：对检索结果列表做过滤 / 替换 / 重排。

    对应真实：llama_index/core/postprocessor/types.py 的 BaseNodePostprocessor。
    """

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        raise NotImplementedError


class SimilarityPostprocessor(BaseNodePostprocessor):
    """按相似度阈值过滤：保留 score >= similarity_cutoff 的节点。"""

    def __init__(self, similarity_cutoff: float = 0.0) -> None:
        self.similarity_cutoff = similarity_cutoff

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        return [nws for nws in nodes if (nws.score or 0.0) >= self.similarity_cutoff]


class KeywordNodePostprocessor(BaseNodePostprocessor):
    """关键词包含 / 排除过滤：判断依据是 node.get_content()（含 metadata），子串匹配（小写化）。"""

    def __init__(
        self,
        required_keywords: Optional[list[str]] = None,
        exclude_keywords: Optional[list[str]] = None,
    ) -> None:
        self.required_keywords = required_keywords or []
        self.exclude_keywords = exclude_keywords or []

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        kept: list[NodeWithScore] = []
        for nws in nodes:
            content = nws.node.get_content().lower()
            if any(kw.lower() not in content for kw in self.required_keywords):
                continue
            if any(kw.lower() in content for kw in self.exclude_keywords):
                continue
            kept.append(nws)
        return kept


class MetadataReplacementPostProcessor(BaseNodePostprocessor):
    """用节点 metadata 里的某个字段替换正文（句子窗口检索的典型用法）。

    对应真实：llama_index/core/postprocessor/metadata_replacement.py。
    """

    def __init__(self, target_metadata_key: str = "window") -> None:
        self.target_metadata_key = target_metadata_key

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        out: list[NodeWithScore] = []
        for nws in nodes:
            metadata = dict(nws.node.metadata)
            if self.target_metadata_key in metadata:
                new_node = TextNode(
                    node_id=nws.node.node_id,
                    text=str(metadata[self.target_metadata_key]),
                    metadata=metadata,
                    relationships=dict(nws.node.relationships),
                )
                out.append(NodeWithScore(node=new_node, score=nws.score))
            else:
                out.append(nws)
        return out


class LLMRerank(BaseNodePostprocessor):
    """LLM 重排序：让模型从候选里挑序号，按模型顺序返回前 top_n。

    对应真实：llama_index/core/postprocessor/llm_rerank.py。
    mini 版简化：真实版带候选压缩 / 结构化输出，mini 版正则解析序号；
    重排后保留原 score，原为 None 则记 0.0。
    """

    def __init__(
        self,
        llm: LLM,
        top_n: int = 2,
        prompt_template: Optional[Any] = None,
    ) -> None:
        self._llm = llm
        self.top_n = top_n
        self._prompt_template = prompt_template
        self.last_prompt: str = ""

    def _build_prompt(self, nodes: list[NodeWithScore]) -> str:
        lines: list[str] = []
        for i, nws in enumerate(nodes, start=1):
            content = nws.node.get_content()[:80]
            lines.append(f"{i}. text: {content}")
        return "\n".join(lines)

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        if not nodes:
            return []
        prompt = self._build_prompt(nodes)
        self.last_prompt = prompt
        response = self._llm.complete(prompt).text
        numbers = re.findall(r"\d+", response)
        picked: list[int] = []
        for raw in numbers:
            idx = int(raw)
            if 1 <= idx <= len(nodes) and (idx - 1) not in picked:
                picked.append(idx - 1)
        if not picked:
            picked = list(range(min(self.top_n, len(nodes))))
        picked = picked[: self.top_n]
        out: list[NodeWithScore] = []
        for idx in picked:
            nws = nodes[idx]
            score = nws.score if nws.score is not None else 0.0
            out.append(NodeWithScore(node=nws.node, score=score))
        return out


def apply_postprocessors(
    nodes: list[NodeWithScore],
    postprocessors: Optional[list[BaseNodePostprocessor]],
    query_str: Optional[str] = None,
) -> list[NodeWithScore]:
    """顺次执行后处理链；postprocessors 为空时原样返回。"""
    if not postprocessors:
        return nodes
    current = nodes
    for pp in postprocessors:
        current = pp.postprocess_nodes(current, query_str=query_str)
    return current
