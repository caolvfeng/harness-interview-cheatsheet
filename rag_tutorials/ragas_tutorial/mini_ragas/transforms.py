"""图谱变换：文本切分、摘要 / 关键词 / 实体 / 主题抽取与相似度构建。

真实源码锚点
------------
- 真实侧 ``src/ragas/testset/transformations/``：``HeadlineSplitter``、
  ``SummaryExtractor``、``KeyphrasesExtractor``、``TitleExtractor``、
  ``HeadlinesExtractor``、``NERExtractor``、``ThemesExtractor`` 等抽取器，
  写入节点属性键 summary / keyphrases / title / headlines / entities /
  themes / embedding（P1-6：不是 keywords / topics）。

mini 简化点
-----------
- 全部规则化：按句读切分、词面集合抽取，不调 LLM；``Parallel`` 组合在
  mini 内按确定性顺序串行执行（真实侧可并发），结果与顺序无关时等价。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

from .graph import KnowledgeGraph, Node
from .utils import entity_set, split_sentences, tokenize


class Transform:
    """图谱变换基类：可调用对象，对整张图谱做属性 enrich。"""

    name: str = "transform"

    def __call__(self, kg: KnowledgeGraph) -> None:
        """应用变换（子类覆写）。"""
        raise NotImplementedError


class Parallel(Transform):
    """变换组合：把多个变换打包为一个节点（mini 内串行执行，口径确定性）。

    Args:
        transforms: 子变换序列。
    """

    name = "parallel"

    def __init__(self, transforms: Sequence[Transform]) -> None:
        self.transforms: List[Transform] = list(transforms)

    def __call__(self, kg: KnowledgeGraph) -> None:
        for transform in self.transforms:
            transform(kg)


def _node_text(node: Node) -> str:
    """取节点原始文本：properties.text 优先，否则用节点标题。"""
    text = node.properties.get("text")
    if text is None:
        return node.title
    return str(text)


class HeadlineSplitter(Transform):
    """按行 / 句读把文本拆为头条列表，写入 ``headlines`` 属性。"""

    name = "headline_splitter"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            text = _node_text(node)
            headlines = [line.strip() for line in text.splitlines() if line.strip()]
            if not headlines:
                headlines = split_sentences(text)
            node.properties["headlines"] = headlines


class HeadlinesExtractor(Transform):
    """从头条列表抽取 headline 关键词（与 splitter 配合，写入 ``headlines``）。"""

    name = "headlines_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            headlines = node.properties.get("headlines")
            if not headlines:
                headlines = split_sentences(_node_text(node))
            node.properties["headlines"] = list(headlines)


class SummaryExtractor(Transform):
    """抽取摘要：首句作为 summary（真实侧由 LLM 生成摘要）。"""

    name = "summary_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            sentences = split_sentences(_node_text(node))
            node.properties["summary"] = sentences[0] if sentences else node.title


class TitleExtractor(Transform):
    """抽取标题：头条首句或首个关键词，写入 ``title`` 属性。"""

    name = "title_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            headlines = node.properties.get("headlines") or split_sentences(
                _node_text(node)
            )
            if headlines:
                node.properties["title"] = str(headlines[0])
            else:
                node.properties["title"] = node.title


class KeyphrasesExtractor(Transform):
    """抽取关键词短语：token 集合，写入 ``keyphrases`` 属性。"""

    name = "keyphrases_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            phrases = tokenize(_node_text(node))
            # 保序去重。
            seen: set[str] = set()
            ordered: List[str] = []
            for phrase in phrases:
                if phrase not in seen:
                    seen.add(phrase)
                    ordered.append(phrase)
            node.properties["keyphrases"] = ordered


class NERExtractor(Transform):
    """规则化实体抽取：实体 token 集合，写入 ``entities`` 属性。"""

    name = "ner_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            existing = node.properties.get("entities")
            if existing:
                node.properties["entities"] = list(existing)
                continue
            node.properties["entities"] = sorted(entity_set(_node_text(node)))


class ThemesExtractor(Transform):
    """抽取主题：由关键词归并得到主题列表，写入 ``themes`` 属性。"""

    name = "themes_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            if node.properties.get("themes"):
                continue
            phrases = node.properties.get("keyphrases") or tokenize(
                _node_text(node)
            )
            # mini 近似：前 3 个关键词作为主题（确定性截断）。
            node.properties["themes"] = list(phrases[:3])


class JaccardSimilarityBuilder(Transform):
    """节点两两 Jaccard 相似度，回填到连边 ``similarity`` 属性。"""

    name = "jaccard_similarity_builder"

    def __call__(self, kg: KnowledgeGraph) -> None:
        token_sets: Dict[str, set[str]] = {
            node.title: set(tokenize(_node_text(node))) for node in kg.nodes()
        }
        for rel in kg.relationships():
            left = token_sets.get(rel.source, set())
            right = token_sets.get(rel.target, set())
            union = left | right
            if not union:
                rel.similarity = 0.0
            else:
                rel.similarity = round(len(left & right) / len(union), 6)


class OverlapScoreBuilder(Transform):
    """文档节点与实体节点的 token 重合分，写入关系 ``properties["overlap"]``。"""

    name = "overlap_score_builder"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for rel in kg.relationships():
            source = kg.get_node(rel.source)
            target = kg.get_node(rel.target)
            if source is None or target is None:
                continue
            source_tokens = set(tokenize(_node_text(source)))
            target_tokens = set(tokenize(_node_text(target)))
            if not source_tokens:
                overlap = 0.0
            else:
                overlap = len(source_tokens & target_tokens) / len(source_tokens)
            rel.properties["overlap"] = round(overlap, 6)


def apply_transforms(kg: KnowledgeGraph, transforms: Sequence[Transform]) -> KnowledgeGraph:
    """依次应用变换序列（支持 ``Parallel`` 组合），原地修改图谱并返回。

    Args:
        kg: 待 enrich 的知识图谱。
        transforms: 变换序列。

    Returns:
        同一 ``KnowledgeGraph`` 实例。
    """
    for transform in transforms:
        transform(kg)
    return kg
