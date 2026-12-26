"""mini_lightrag：LightRAG 教学内核（零第三方依赖、确定性、可离线运行）。

本包是 ``HKUDS/LightRAG`` 的教学镜像：真实侧只做源码锚点精读，mini 侧提供
可运行的最小实现，覆盖分块、抽取、归并、建图、画像、双级关键词、五种查询模式、
上下文组装、作业队列、评测与配置。
"""

from __future__ import annotations

__version__ = "0.1.0"

from .api import (
    ROUTES,
    Job,
    JobQueue,
    JobStatus,
    Workspace,
    handle_request,
    list_routes,
)
from .chunker import (
    STRATEGIES,
    STRATEGY_FIX,
    STRATEGY_PARAGRAPH,
    STRATEGY_RECURSIVE,
    STRATEGY_VECTOR,
    ChunkConfig,
    chunk_document,
)
from .config import MAX_ASYNC, Config, default_config
from .docstatus import DocStatusStorage, list_statuses
from .embedding import EMBEDDING_DIM, HashEmbedding, cosine, embed
from .errors import (
    ERROR_REGISTRY,
    ConflictError,
    ExtractionError,
    LightRAGError,
    NotFoundError,
    QueryError,
    StorageError,
    ValidationError,
    error_from_dict,
)
from .eval import (
    citation_coverage,
    entity_names,
    extraction_report,
    f1_score,
    faithfulness_proxy,
    precision_recall,
    relation_keys,
    retrieval_report,
)
from .extract import (
    ENTITY_TYPES,
    EXTRACTION_GLEANING_DEFAULT,
    extract_entities_relations,
    normalize_entity_record,
    parse_extraction_json,
    parse_pipe_records,
)
from .graph import GraphStorage, community_label
from .keywords import HL_KEYWORDS, LL_KEYWORDS, KeywordResult, extract_keywords, fallback_keywords
from .kv import (
    CACHE_KIND_CHUNK,
    CACHE_KIND_ENTITY,
    CACHE_KIND_RELATION,
    KVStorage,
    LLMCache,
    prompt_hash,
)
from .llm import (
    LLMRole,
    MODEL_ROUTES,
    ROLE_NAMES,
    RoleLLM,
    ScriptedLLM,
    default_role_llm,
    estimate_text_tokens,
)
from .merge import (
    DUPLICATE_KEEP_MAX,
    MAX_DESCRIPTION_LEN,
    merge_description,
    merge_entities,
    merge_relations,
    normalize_name,
    normalize_relation_key,
)
from .observability import (
    EVENT_DELETE,
    EVENT_EXTRACTION,
    EVENT_PROGRESS,
    EVENT_QUERY,
    EVENT_RETRY,
    Metrics,
    ProgressEvent,
)
from .pipeline import LightRAGEngine, create_engine
from .prompts import (
    EXTRACTION_PROMPT,
    GLOBAL_GENERATION_PROMPT,
    HL_KEYWORD_LABEL,
    HYBRID_GENERATION_PROMPT,
    KEYWORDS_DELIMITER,
    KEYWORDS_PROMPT,
    LOCAL_GENERATION_PROMPT,
    LL_KEYWORD_LABEL,
    MIX_GENERATION_PROMPT,
    NAIVE_GENERATION_PROMPT,
    PROMPT_REGISTRY,
    RECORD_DELIMITER,
    TUPLE_DELIMITER,
    render,
    required_variables,
)
from .query import (
    QueryMode,
    assemble_context,
    build_global_context,
    build_hybrid_context,
    build_local_context,
    build_mix_context,
    build_naive_context,
    render_context_block,
    run_query,
)
from .rerank import rerank, score_overlap
from .types import (
    Chunk,
    DocStatus,
    EntityNode,
    IngestStats,
    QueryContext,
    QueryCost,
    QueryParam,
    QueryResult,
    Relation,
    SourceEntry,
    SourceKind,
    as_dict,
    estimate_tokens,
)
from .vectorstore import (
    DEFAULT_THRESHOLD,
    KIND_CHUNK,
    KIND_ENTITY,
    KIND_RELATION,
    VECTOR_KINDS,
    VectorStorage,
)

__all__ = [
    # errors
    "LightRAGError",
    "ValidationError",
    "NotFoundError",
    "StorageError",
    "ExtractionError",
    "QueryError",
    "ConflictError",
    "ERROR_REGISTRY",
    "error_from_dict",
    # types
    "Chunk",
    "EntityNode",
    "Relation",
    "DocStatus",
    "SourceKind",
    "SourceEntry",
    "QueryParam",
    "QueryCost",
    "QueryContext",
    "QueryResult",
    "IngestStats",
    "estimate_tokens",
    "as_dict",
    # embedding
    "EMBEDDING_DIM",
    "HashEmbedding",
    "cosine",
    "embed",
    # chunker
    "STRATEGY_FIX",
    "STRATEGY_RECURSIVE",
    "STRATEGY_VECTOR",
    "STRATEGY_PARAGRAPH",
    "STRATEGIES",
    "ChunkConfig",
    "chunk_document",
    # llm
    "LLMRole",
    "MODEL_ROUTES",
    "ROLE_NAMES",
    "estimate_text_tokens",
    "ScriptedLLM",
    "RoleLLM",
    "default_role_llm",
    # prompts
    "TUPLE_DELIMITER",
    "RECORD_DELIMITER",
    "KEYWORDS_DELIMITER",
    "HL_KEYWORD_LABEL",
    "LL_KEYWORD_LABEL",
    "EXTRACTION_PROMPT",
    "KEYWORDS_PROMPT",
    "NAIVE_GENERATION_PROMPT",
    "LOCAL_GENERATION_PROMPT",
    "GLOBAL_GENERATION_PROMPT",
    "HYBRID_GENERATION_PROMPT",
    "MIX_GENERATION_PROMPT",
    "PROMPT_REGISTRY",
    "render",
    "required_variables",
    # extract
    "ENTITY_TYPES",
    "EXTRACTION_GLEANING_DEFAULT",
    "parse_extraction_json",
    "parse_pipe_records",
    "normalize_entity_record",
    "extract_entities_relations",
    # merge
    "MAX_DESCRIPTION_LEN",
    "DUPLICATE_KEEP_MAX",
    "normalize_name",
    "merge_description",
    "normalize_relation_key",
    "merge_entities",
    "merge_relations",
    # graph
    "community_label",
    "GraphStorage",
    # kv
    "CACHE_KIND_ENTITY",
    "CACHE_KIND_RELATION",
    "CACHE_KIND_CHUNK",
    "KVStorage",
    "LLMCache",
    "prompt_hash",
    # vectorstore
    "KIND_CHUNK",
    "KIND_ENTITY",
    "KIND_RELATION",
    "DEFAULT_THRESHOLD",
    "VECTOR_KINDS",
    "VectorStorage",
    # docstatus
    "DocStatusStorage",
    "list_statuses",
    # keywords
    "HL_KEYWORDS",
    "LL_KEYWORDS",
    "KeywordResult",
    "fallback_keywords",
    "extract_keywords",
    # query
    "QueryMode",
    "build_naive_context",
    "build_local_context",
    "build_global_context",
    "build_hybrid_context",
    "build_mix_context",
    "assemble_context",
    "render_context_block",
    "run_query",
    # rerank
    "score_overlap",
    "rerank",
    # pipeline
    "LightRAGEngine",
    "create_engine",
    # api
    "Job",
    "JobStatus",
    "JobQueue",
    "Workspace",
    "ROUTES",
    "handle_request",
    "list_routes",
    # observability
    "EVENT_EXTRACTION",
    "EVENT_RETRY",
    "EVENT_PROGRESS",
    "EVENT_QUERY",
    "EVENT_DELETE",
    "ProgressEvent",
    "Metrics",
    # eval
    "precision_recall",
    "f1_score",
    "entity_names",
    "relation_keys",
    "extraction_report",
    "retrieval_report",
    "faithfulness_proxy",
    "citation_coverage",
    # config
    "MAX_ASYNC",
    "Config",
    "default_config",
]
