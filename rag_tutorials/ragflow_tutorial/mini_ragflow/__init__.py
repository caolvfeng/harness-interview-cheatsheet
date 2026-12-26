# -*- coding: utf-8 -*-
"""mini_ragflow —— RAGFlow 工程化教程纯 Python 教学内核。

零第三方依赖、Python 3.12 标准库；按「领域对象 → 队列 → 解析 → 分块 → 引擎 → 检索 →
知识编译 → 对话 → 工作流 → Agent → 安全 → 评测」分层复刻真实 RAGFlow 的 Harness 组成。
真实源码锚点：`internal/` 各包（见各模块 docstring）。
"""

__version__ = "0.1.0"

from .errors import (
    ConfigError,
    NotFoundError,
    PermissionDeniedError,
    ParseError,
    RagFlowError,
    RetrievalError,
    SecurityError,
    TaskStateError,
    ValidationError,
    WorkflowError,
)
from .entities import (
    FIXED_TIME,
    Chunk,
    Conversation,
    Document,
    Knowledgebase,
    Message,
    ModelConfig,
    ParserType,
    Task,
    TaskStatus,
    Tenant,
    new_id,
)
from .repo import MemoryDB
from .queue import TaskQueue
from .deepdoc import (
    OCR_GLYPHS,
    Block,
    ParsedDoc,
    Table,
    classify_line,
    parse_document,
    reading_order,
)
from .chunker import CHUNK_METHODS, chunk_document, chunk_stats
from .embedding import (
    DEFAULT_DIM,
    bm25_scores,
    cosine,
    estimate_tokens,
    hash_embed,
    tokenize,
)
from .docengine import DocEngine, MemoryDocEngine
from .retrieval import RetrievalResult, hybrid_search, rerank, rrf_fuse, weighted_fuse
from .llm import LLMAdapter, PROMPT_TEMPLATES, ScriptedModel, render_prompt
from .knowledge import (
    ENTITY_LEXICON,
    GraphIndex,
    KbCompile,
    KnowledgeCompiler,
    SummaryTree,
    extract_entities,
    extract_relations,
)
from .dialog import Answer, Citation, DialogService, REFUSAL_TEXT
from .workflow import CanvasWorkflow, WorkflowRun, validate
from .agent import AgentResult, AgenticRAG, ToolRegistry, ToolSpec
from .security import (
    ALLOWED_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    check_url,
    scan_injection,
    validate_upload,
)
from .evalmetrics import (
    citation_accuracy,
    chunk_coverage,
    faithfulness,
    hit_at_k,
    mrr,
    parse_quality,
    recall_at_k,
    refusal_accuracy,
)

__all__ = [
    "__version__",
    # errors
    "RagFlowError", "ValidationError", "NotFoundError", "PermissionDeniedError",
    "TaskStateError", "ParseError", "RetrievalError", "SecurityError",
    "WorkflowError", "ConfigError",
    # entities
    "TaskStatus", "ParserType", "Knowledgebase", "Document", "Task", "Chunk",
    "Message", "Conversation", "ModelConfig", "Tenant", "new_id", "FIXED_TIME",
    # repo / queue
    "MemoryDB", "TaskQueue",
    # deepdoc
    "Block", "Table", "ParsedDoc", "classify_line", "parse_document",
    "reading_order", "OCR_GLYPHS",
    # chunker / embedding
    "CHUNK_METHODS", "chunk_document", "chunk_stats",
    "tokenize", "hash_embed", "cosine", "bm25_scores", "estimate_tokens", "DEFAULT_DIM",
    # engine / retrieval
    "DocEngine", "MemoryDocEngine",
    "rrf_fuse", "weighted_fuse", "rerank", "hybrid_search", "RetrievalResult",
    # llm
    "LLMAdapter", "ScriptedModel", "render_prompt", "PROMPT_TEMPLATES",
    # knowledge
    "extract_entities", "extract_relations", "GraphIndex", "SummaryTree",
    "KnowledgeCompiler", "KbCompile", "ENTITY_LEXICON",
    # dialog
    "Citation", "Answer", "DialogService", "REFUSAL_TEXT",
    # workflow / agent
    "validate", "CanvasWorkflow", "WorkflowRun",
    "ToolSpec", "ToolRegistry", "AgenticRAG", "AgentResult",
    # security
    "ALLOWED_EXTENSIONS", "MAX_UPLOAD_BYTES", "validate_upload", "scan_injection", "check_url",
    # evalmetrics
    "hit_at_k", "recall_at_k", "mrr", "faithfulness", "citation_accuracy",
    "parse_quality", "chunk_coverage", "refusal_accuracy",
]
