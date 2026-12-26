"""mini_lightrag 数据类型。

真实源码锚点
------------
- 真实 LightRAG 的数据结构定义在 ``lightrag/types.py``（``Chunk``、
  ``Entity``、``Relation``、``QueryParam``、``QueryContext``、``QueryResult``
  等），``lightrag/constants.py`` 提供状态枚举与默认常量。

mini 简化点
-----------
- 全部使用标准库 ``dataclasses`` / ``Enum``；不依赖真实侧的 ``TypedDict`` 与
  后端 schema。字段集合是教程讲解所需的最小子集，命名与真实侧保持可对照。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class DocStatus(str, Enum):
    """文档处理状态枚举。

    对应真实侧 ``lightrag/constants.py`` 中的文档状态常量：文档从入队到
    抽取建图完成依次流转，``failed`` 保留错误信息供重试。
    """

    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class SourceKind(str, Enum):
    """上下文来源标签，对应讲义中实体 / 关系 / 片段三类证据。

    - ``ENTITY``：图节点描述（``EntityNode``）。
    - ``RELATION``：图边描述（``Relation``）。
    - ``CHUNK``：原文片段向量召回（``Chunk``）。
    """

    ENTITY = "entity"
    RELATION = "relation"
    CHUNK = "chunk"


@dataclass
class Chunk:
    """原文片段，对应真实侧 ``types.Chunk``。

    Attributes:
        id: 全局递增片段编号，格式 ``chk-0001``（进程内计数器，跨文档不重）。
        content: 片段正文。
        tokens: 估算 token 数（字符 / 4 的教学近似）。
        doc_id: 所属文档编号。
        chunk_order: 在所属文档内的顺序，从 0 起。
    """

    id: str
    content: str
    tokens: int
    doc_id: str
    chunk_order: int


@dataclass
class EntityNode:
    """图节点（实体），对应真实侧 ``types.Entity`` / KG 节点。

    Attributes:
        name: 规范化后的实体名（``merge.normalize_name`` 产物）。
        type: 实体类型（``extract.ENTITY_TYPES`` 之一或 LLM 自报）。
        description: 归并后的实体画像描述。
        source_id: 首次出现的片段编号。
        degree: 图度数（关联关系条数，建图时累计）。
        community: 社区标签（``graph.community_label`` 派生的确定性桶号）。
    """

    name: str
    type: str = "UNKNOWN"
    description: str = ""
    source_id: str = ""
    degree: int = 0
    community: str = ""


@dataclass
class Relation:
    """图边（实体关系），对应真实侧 ``types.Relation`` / KG 边。

    Attributes:
        src: 起点实体名（规范化）。
        tgt: 终点实体名（规范化）。
        description: 归并后的关系描述。
        keywords: 关系关键词列表（用于 global 检索匹配）。
        weight: 关系权重（重复出现累计，封顶）。
        source_id: 首次出现的片段编号。
    """

    src: str
    tgt: str
    description: str = ""
    keywords: List[str] = field(default_factory=list)
    weight: float = 1.0
    source_id: str = ""


@dataclass
class SourceEntry:
    """组装进上下文的一条证据，带来源标签便于讲义对照与引用。

    Attributes:
        kind: 来源标签（entity / relation / chunk）。
        ref_id: 对应实体名 / 关系键 / 片段编号。
        text: 进入 prompt 的文本。
        score: 检索打分（确定性词覆盖 / 余弦，便于排序与快照）。
    """

    kind: SourceKind
    ref_id: str
    text: str
    score: float = 0.0


@dataclass
class QueryParam:
    """查询参数，对应真实侧 ``types.QueryParam``。

    Attributes:
        mode: 查询模式（``query.QueryMode``）。
        top_k: 每类证据召回上限。
        max_total_tokens: 上下文 token 预算（教学字符估算口径）。
        include_entities: 是否把实体描述纳入上下文。
        include_relations: 是否把关系描述纳入上下文。
        include_chunks: 是否把原文片段纳入上下文。
        min_score: 向量 / 词覆盖打分下限。
    """

    mode: str = "mix"  # 与真实侧 QueryParam.mode 默认值 mix 一致
    top_k: int = 5
    max_total_tokens: int = 1200
    include_entities: bool = True
    include_relations: bool = True
    include_chunks: bool = True
    min_score: float = 0.0


@dataclass
class QueryCost:
    """一次查询 / 抽取的成本记账，对应真实侧 ``pipeline_metrics`` 与 token 统计。

    Attributes:
        prompt_tokens: 估算输入 token。
        response_tokens: 估算输出 token。
        llm_calls: LLM 调用次数。
        entities_hit: 命中实体数。
        relations_hit: 命中关系数。
        chunks_hit: 命中片段数。
    """

    prompt_tokens: int = 0
    response_tokens: int = 0
    llm_calls: int = 0
    entities_hit: int = 0
    relations_hit: int = 0
    chunks_hit: int = 0


@dataclass
class QueryContext:
    """组装后的查询上下文，对应真实侧 ``types.QueryContext``。

    Attributes:
        contexts: 按预算裁剪后的证据列表（``SourceEntry``）。
        sources: 去重后的来源键集合（``kind:ref_id``）。
        token_estimate: 上下文估算 token 数。
        dropped: 因超预算被裁剪的证据条数。
    """

    contexts: List[SourceEntry] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    token_estimate: int = 0
    dropped: int = 0


@dataclass
class QueryResult:
    """查询返回结果，对应真实侧 ``types.QueryResult``。

    Attributes:
        answer: 生成答案（mini 为脚本化 / 模板化产物，不调真模型）。
        mode: 实际使用的查询模式。
        context: 组装后的上下文。
        cost: 成本记账。
        sources: 引用来源列表（与 ``context.sources`` 对齐）。
        insufficient: 证据不足时置 True（对应真实侧拒答分支）。
    """

    answer: str
    mode: str
    context: QueryContext = field(default_factory=QueryContext)
    cost: QueryCost = field(default_factory=QueryCost)
    sources: List[str] = field(default_factory=list)
    insufficient: bool = False


@dataclass
class IngestStats:
    """一次批量导入的统计快照，对应真实侧 pipeline 进度事件。

    Attributes:
        documents: 处理文档数。
        chunks: 片段总数。
        entities: 实体总数。
        relations: 关系总数。
        errors: 失败条目数。
    """

    documents: int = 0
    chunks: int = 0
    entities: int = 0
    relations: int = 0
    errors: int = 0


def estimate_tokens(text: str) -> int:
    """教学 token 估算：英文 / 数字按 4 字符、中文按 1 字近似，向下取整至少 1。

    对应真实侧 ``tiktoken_cache`` 精确分词；mini 不引入 tiktoken，只给可复现的
    字符口径，用于上下文预算裁剪与成本记账。
    """
    import re
    import unicodedata

    if not text:
        return 0
    text = unicodedata.normalize("NFKC", text)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    other = len(text) - cjk
    return max(1, cjk + other // 4)


def as_dict(obj: Any) -> Dict[str, Any]:
    """dataclass → 字典（教学快照序列化用，标准库 ``dataclasses.asdict`` 封装）。"""
    import dataclasses

    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    return dict(obj) if isinstance(obj, dict) else {"value": obj}
