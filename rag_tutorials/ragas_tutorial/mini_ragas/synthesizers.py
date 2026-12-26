"""测试集合成器：单跳 / 多跳、具体 / 抽象查询生成与批量装配。

真实侧 ``src/ragas/testset/synthesizers/``：三个具体合成器显式覆写 ``name``
（P1-4）；``generate()`` 的 testset_size 必填、num_personas=3、raise_exceptions=True
（P1-5，与 evaluate 默认相反）。mini 查询由图谱节点标题 / 属性规则拼接，不调 LLM，
按排序后节点确定性取前 testset_size 条，不足时循环填充。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence

from .errors import SynthesizerError, ValidationError
from .graph import KnowledgeGraph, Node
from .schema import SingleTurnSample
from .utils import camel_to_snake


class QueryLength(Enum):
    """查询长度档位。"""

    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class QueryStyle(Enum):
    """查询风格：具体实体导向 / 抽象主题导向。"""

    SPECIFIC = "specific"
    ABSTRACT = "abstract"


class Scenario(Enum):
    """查询场景：单跳具体 / 多跳抽象 / 多跳具体。"""

    SINGLE_HOP_SPECIFIC = "single_hop_specific"
    MULTI_HOP_ABSTRACT = "multi_hop_abstract"
    MULTI_HOP_SPECIFIC = "multi_hop_specific"


class TestsetSize:
    """测试集规模档位（教学标签；真实侧 testset_size 为正整数必填）。"""

    SMALL = 10
    MEDIUM = 50
    LARGE = 100


class BaseSynthesizer:
    """合成器基类：name 缺省由类名转 snake_case，子类可显式覆写。"""

    name: str = ""
    property_name: str = "entities"

    def __post_init__(self) -> None:
        if not self.name:
            self.name = camel_to_snake(type(self).__name__)

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        """由图谱生成查询候选（子类覆写）。"""
        raise NotImplementedError

    def _property_values(self, node: Node) -> List[str]:
        """读取节点属性列表值，缺失回空列表。"""
        value = node.properties.get(self.property_name)
        return [str(v) for v in value] if isinstance(value, list) else []


class SingleHopSpecificQuerySynthesizer(BaseSynthesizer):
    """单跳具体查询合成器：每个实体生成一条围绕单节点的具体问题。"""

    name = "single_hop_specific_query_synthesizer"
    property_name = "entities"

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        for node in kg.nodes():
            for entity in self._property_values(node) or [node.title]:
                candidates.append({
                    "user_input": f"请说明 {entity} 相关的信息",
                    "style": QueryStyle.SPECIFIC.value,
                    "scenario": Scenario.SINGLE_HOP_SPECIFIC.value,
                    "target": entity,
                })
        return candidates


class MultiHopAbstractQuerySynthesizer(BaseSynthesizer):
    """多跳抽象查询合成器：按主题跨节点聚合，生成抽象问题。"""

    name = "multi_hop_abstract_query_synthesizer"
    property_name = "themes"

    @property
    def abstract_property_name(self) -> str:
        """抽象属性键（真实侧字段名 ``abstract_property_name``）。"""
        return self.property_name

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        themes: List[str] = []
        for node in kg.nodes():
            for theme in self._property_values(node):
                if theme not in themes:
                    themes.append(theme)
        return [{
            "user_input": f"围绕 {theme}，各节点之间是如何关联的",
            "style": QueryStyle.ABSTRACT.value,
            "scenario": Scenario.MULTI_HOP_ABSTRACT.value,
            "target": theme,
        } for theme in themes]


class MultiHopSpecificQuerySynthesizer(BaseSynthesizer):
    """多跳具体查询合成器：串联同一节点的多个实体，生成跨实体问题。"""

    name = "multi_hop_specific_query_synthesizer"
    property_name = "entities"

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        for node in kg.nodes():
            entities = self._property_values(node)
            if len(entities) >= 2:
                left, right = entities[0], entities[1]
                candidates.append({
                    "user_input": f"请对比 {left} 与 {right} 的关联与区别",
                    "style": QueryStyle.SPECIFIC.value,
                    "scenario": Scenario.MULTI_HOP_SPECIFIC.value,
                    "targets": [left, right],
                })
        return candidates


@dataclass
class Testset:
    """合成测试集：样本列表 + 元信息。"""

    samples: List[SingleTurnSample] = field(default_factory=list)
    name: Optional[str] = None

    def to_list(self) -> List[Dict[str, Any]]:
        """序列化为字典列表。"""
        return [sample.to_dict() for sample in self.samples]

    def __len__(self) -> int:
        return len(self.samples)


def _default_synthesizers() -> Dict[Scenario, BaseSynthesizer]:
    """场景 → 合成器实例映射。"""
    return {
        Scenario.SINGLE_HOP_SPECIFIC: SingleHopSpecificQuerySynthesizer(),
        Scenario.MULTI_HOP_ABSTRACT: MultiHopAbstractQuerySynthesizer(),
        Scenario.MULTI_HOP_SPECIFIC: MultiHopSpecificQuerySynthesizer(),
    }


def generate_testset(
    kg: KnowledgeGraph,
    testset_size: int,
    distributions: Optional[Dict[str, float]] = None,
    num_personas: int = 3,
    query_length: QueryLength = QueryLength.MEDIUM,
    raise_exceptions: bool = True,
) -> Testset:
    """从知识图谱合成测试集（对应真实侧 ``testset.generate`` 入口）。

    Args:
        kg: 知识图谱。
        testset_size: 样本目标条数（必填，无默认值）。
        distributions: 场景分布 ``{场景名: 权重}``；缺省全部走单跳具体。
        num_personas: 角色数，默认 3。
        query_length: 查询长度档位，写入样本 ``query_length``。
        raise_exceptions: 图谱无可合成样本时是否上抛（默认 True）。
    """
    if testset_size is None:
        raise ValidationError("testset_size is required")
    if int(testset_size) <= 0:
        raise ValidationError("testset_size must be positive")
    if num_personas <= 0:
        raise ValidationError("num_personas must be positive")

    synthesizers = _default_synthesizers()
    scenario_order = list(Scenario)
    if distributions:
        unknown = set(distributions) - {s.value for s in Scenario}
        if unknown:
            raise SynthesizerError(f"unknown scenario: {sorted(unknown)[0]}")
        scenario_order = [Scenario(value) for value in distributions]

    candidates: List[Dict[str, Any]] = []
    for scenario in scenario_order:
        candidates.extend(synthesizers[scenario].synthesize(kg))

    if not candidates:
        if raise_exceptions:
            raise SynthesizerError("no synthesizable candidates in knowledge graph")
        return Testset(name="empty")

    personas = [f"persona-{index + 1}" for index in range(num_personas)]
    samples: List[SingleTurnSample] = []
    for index in range(int(testset_size)):
        candidate = candidates[index % len(candidates)]
        samples.append(SingleTurnSample(
            user_input=candidate["user_input"],
            persona_name=personas[index % num_personas],
            query_style=candidate["style"],
            query_length=query_length.value,
        ))
    return Testset(samples=samples, name=f"testset-{testset_size}")
