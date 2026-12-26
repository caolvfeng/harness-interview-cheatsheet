"""mini_weknora —— WeKnora 工程化教程的纯 Python 教学内核。

零第三方依赖（Python 3.12 标准库），确定性 ID 与固定错误文案；
真实机制对应关系见 ``_work/KERNEL_NOTES.md``，公开符号速查见 ``_work/KERNEL_API.md``。
"""

from __future__ import annotations

__version__ = "0.1.0"

# ---------------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------------
from .errors import (
    ERROR_CODES,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    QuotaError,
    ValidationError,
    WeKnoraError,
    role_denied,
)

# ---------------------------------------------------------------------------
# entities
# ---------------------------------------------------------------------------
from .entities import (
    AgentConfig,
    AuditRecord,
    Chunk,
    ChunkType,
    Citation,
    DataSourceConfig,
    KBType,
    Knowledge,
    KnowledgeBase,
    MemoryItem,
    Message,
    ModelSpec,
    OrgRole,
    ParsedKind,
    Session,
    TaskRecord,
    Tenant,
    TenantMember,
    TenantRole,
    TaskStatus,
    TaskStage,
    User,
    WikiPage,
    WikiVersion,
)

# ---------------------------------------------------------------------------
# store / rbac / crypto / security
# ---------------------------------------------------------------------------
from .store import MemoryStore
from .rbac import (
    ORG_ROLE_LEVEL,
    TENANT_ROLE_LEVEL,
    AccessContext,
    can_access_kb,
    has_org_permission,
    has_tenant_permission,
    require_kb_access,
    require_tenant_role,
)
from .crypto import (
    ENCRYPTED_PREFIX,
    SYSTEM_KEY_BYTES,
    CredentialBox,
    mask,
    sign_grant,
    validate_system_key,
    verify_grant,
)
from .security import (
    INJECTION_PATTERNS,
    check_command,
    check_mcp_risk,
    check_url,
    check_wiki_pollution,
    scan_injection,
)

# ---------------------------------------------------------------------------
# docreader / chunker / embedding / index
# ---------------------------------------------------------------------------
from .docreader import (
    HANDWRITTEN_OCR,
    ParsedDocument,
    extract_images,
    extract_tables,
    html_to_markdown,
    ocr_fix,
    parse_document,
)
from .chunker import (
    STRATEGIES,
    ChunkConfig,
    chunk_document,
    faq_pairs_from_md,
    heading_path,
    make_parent_child,
)
from .embedding import HASH_DIM, HashEmbedding, LexicalReranker, cosine, tokenize
from .index import BM25_B, BM25_K1, HybridIndex, IndexRecord

# ---------------------------------------------------------------------------
# catalog / retrieval / dialog
# ---------------------------------------------------------------------------
from .catalog import (
    MODEL_KINDS,
    PROVIDERS,
    PROVIDER_COUNT,
    ModelRegistry,
    ModelRouter,
    ScriptedChatModel,
)
from .retrieval import (
    QueryPlan,
    RetrievedChunk,
    RetrievalConfig,
    answer_with_evidence,
    build_prompt,
    format_citations,
    retrieve,
    understand_query,
)
from .dialog import RagService, RagSession

# ---------------------------------------------------------------------------
# agent
# ---------------------------------------------------------------------------
from .agent import (
    ApprovalGate,
    MCPClient,
    MCPServer,
    MemoryStore as AgentMemoryStore,
    AgentRun,
    AgentStep,
    MemoryService,
    ReActAgent,
    SANDBOX_BACKENDS,
    SKILL_SOURCES,
    Sandbox,
    ScriptedBrain,
    SkillCatalog,
    Tool,
    ToolCall,
    ToolRegistry,
)

# ---------------------------------------------------------------------------
# wiki / datasource / tasks / governance / channels / evalmetrics
# ---------------------------------------------------------------------------
from .wiki import WikiBuilder, WikiMaintainer
from .datasource import CONNECTORS, ConnectorConfig, FakeConnector, SyncEngine, SyncResult
from .tasks import STAGES, TaskQueue, run_ingest
from .governance import AuditLogger, Tracer, UsageMeter, langfuse_export
from .channels import CHANNELS, ChannelAdapter, ChannelRouter, InboundMessage
from .evalmetrics import (
    agent_tool_success,
    bleu,
    citation_accuracy,
    faithfulness_proxy,
    mrr,
    recall_at_k,
    refusal_accuracy,
    rouge_l,
    wiki_accuracy,
    wiki_coverage,
)

__all__ = [name for name in dir() if not name.startswith("_")]
