"""领域实体与枚举。

真实源码锚点
------------
- 租户成员角色：``internal/types/tenant_member.go#L21-L32``（owner/admin/contributor/viewer）。
- 组织角色：``internal/types/organization.go#L13-L18``（admin/editor/viewer）。
- 知识库类型：``internal/types/knowledgebase.go#L25-L28``（document/faq/wiki）。
- Chunk 类型：``internal/types/chunk.go#L13-L39``（text/parent_text/image_ocr/...）。
- 消息结构：``internal/types/message.go#L473-L540``（role: user/assistant/system）。
- 任务状态：``internal/types/task.go#L636-L643``（pending/processing/completed/failed）。

mini 简化点
-----------
- 实体全部为 ``@dataclass``，只保留教程链路需要的核心字段；Go 结构体里的
  GORM 标签、JSON 标签、Nullable 字段与多套迁移列被裁剪。
- 枚举值与真实字符串逐字对齐；ID 由 store 内部计数器生成（``kb-1`` 等），
  不使用 uuid4。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# 枚举
# ---------------------------------------------------------------------------


class TenantRole(str, Enum):
    """租户内角色，等级见 ``rbac.TENANT_ROLE_LEVEL``。"""

    OWNER = "owner"
    ADMIN = "admin"
    CONTRIBUTOR = "contributor"
    VIEWER = "viewer"


class OrgRole(str, Enum):
    """跨租户 / 组织角色，等级见 ``rbac.ORG_ROLE_LEVEL``。"""

    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class KBType(str, Enum):
    """知识库类型（真实取值 document / faq / wiki）。"""

    DOCUMENT = "document"
    FAQ = "faq"
    WIKI = "wiki"


class ChunkType(str, Enum):
    """Chunk 类型集合，取值对齐 ``internal/types/chunk.go``。"""

    TEXT = "text"
    PARENT_TEXT = "parent_text"
    IMAGE_OCR = "image_ocr"
    IMAGE_CAPTION = "image_caption"
    SUMMARY = "summary"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    FAQ = "faq"
    WEB_SEARCH = "web_search"
    TABLE_SUMMARY = "table_summary"
    WIKI_PAGE = "wiki_page"


class TaskStatus(str, Enum):
    """异步任务生命周期状态。"""

    PENDING = "pending"
    PROCESSING = "processing"
    RETRYING = "retrying"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD = "dead"


class TaskStage(str, Enum):
    """摄取管线五阶段（见 ``tasks.run_ingest``）。"""

    PARSE = "parse"
    CHUNK = "chunk"
    EMBED = "embed"
    INDEX = "index"
    PUBLISH = "publish"


class ParsedKind(str, Enum):
    """DocReader 识别出的源文件种类。"""

    MARKDOWN = "markdown"
    TEXT = "text"
    HTML = "html"
    CSV = "csv"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# 实体
# ---------------------------------------------------------------------------


@dataclass
class Tenant:
    """租户（真实侧字段：ID/Name/Description，见 ``internal/types/tenant.go``）。"""

    id: str
    name: str
    description: str = ""
    created_seq: int = 0


@dataclass
class User:
    """用户；org_role 为跨租户组织角色。"""

    id: str
    name: str
    email: str = ""
    org_role: str = OrgRole.VIEWER.value


@dataclass
class TenantMember:
    """(user, tenant) 成员关系，携带租户内角色。"""

    user_id: str
    tenant_id: str
    role: str = TenantRole.VIEWER.value


@dataclass
class KnowledgeBase:
    """知识库。真实锚点 ``internal/types/knowledgebase.go#L45-L120``。"""

    id: str
    tenant_id: str
    name: str
    type: str = KBType.DOCUMENT.value
    description: str = ""
    creator_id: str = ""
    embedding_model_id: str = ""
    shared_with: List[str] = field(default_factory=list)
    created_seq: int = 0


@dataclass
class Knowledge:
    """知识库下的一份源文档（真实侧 Knowledge / KnowledgeItem）。"""

    id: str
    tenant_id: str
    kb_id: str
    name: str
    source_type: str = "upload"
    source_ref: str = ""
    deleted: bool = False
    created_seq: int = 0


@dataclass
class Chunk:
    """分块。真实锚点 ``internal/types/chunk.go``；parent_id 指向父块。

    ``id`` 即 chunk_id，进程内全局唯一（跨文档不撞号），也是引用句柄
    ``chunk://<id>`` 的组成部分；``parent_id`` 关联父块（``parent_text``）id。
    """

    id: str
    tenant_id: str
    kb_id: str
    knowledge_id: str
    content: str
    parent_id: str = ""
    heading_path: List[str] = field(default_factory=list)
    kind: str = ChunkType.TEXT.value
    metadata: Dict[str, Any] = field(default_factory=dict)
    tokens: int = 0
    index_text: str = ""


@dataclass
class Session:
    """问答会话。真实锚点 ``internal/types/chat.go`` / message 归属会话。"""

    id: str
    tenant_id: str
    user_id: str
    kb_ids: List[str] = field(default_factory=list)
    title: str = ""
    created_seq: int = 0


@dataclass
class Message:
    """消息。role 取值 user / assistant / system。"""

    id: str
    session_id: str
    role: str
    content: str
    citations: List[Dict[str, Any]] = field(default_factory=list)
    query_plan: Optional[Dict[str, Any]] = None
    is_fallback: bool = False
    created_seq: int = 0


@dataclass
class Citation:
    """引用条目（展示层结构，对齐 References 字段）。"""

    index: int
    kb_id: str
    knowledge_id: str
    chunk_id: str
    score: float = 0.0


@dataclass
class ModelSpec:
    """模型目录条目。kind 取值见 ``catalog.MODEL_KINDS``。"""

    kind: str
    name: str
    provider: str = ""
    model_id: str = ""


@dataclass
class AgentConfig:
    """Agent 编排配置。"""

    name: str
    model_id: str = ""
    tools: List[str] = field(default_factory=list)
    max_steps: int = 8
    stop_on_no_new_evidence: bool = True


@dataclass
class WikiPage:
    """Wiki 页面。真实锚点 ``internal/types`` 下 WikiConfig / wiki 页面同步 Chunk。"""

    id: str
    tenant_id: str
    kb_id: str
    title: str
    markdown: str
    entities: List[str] = field(default_factory=list)
    relations: List[Dict[str, str]] = field(default_factory=list)
    version: int = 1
    created_seq: int = 0


@dataclass
class WikiVersion:
    """页面版本快照，用于回滚。"""

    page_id: str
    version: int
    markdown: str
    note: str = ""
    created_seq: int = 0


@dataclass
class AuditRecord:
    """审计记录。真实锚点 ``internal/types/audit_log.go#L11-L60``。"""

    id: str
    tenant_id: str
    actor: str
    action: str
    resource: str
    detail: Dict[str, Any] = field(default_factory=dict)
    result: str = "success"
    created_seq: int = 0


@dataclass
class DataSourceConfig:
    """外部数据源连接器配置（cursor 用于增量同步）。"""

    id: str
    tenant_id: str
    kind: str
    name: str
    options: Dict[str, Any] = field(default_factory=dict)
    cursor: str = ""
    created_seq: int = 0


@dataclass
class MemoryItem:
    """长期记忆条目；status: pending/approved/rejected。"""

    id: str
    tenant_id: str
    subject: str
    content: str
    status: str = "pending"
    created_seq: int = 0


@dataclass
class TaskRecord:
    """异步任务记录。真实锚点 ``internal/types/task.go`` + task_queue 仓储。"""

    id: str
    tenant_id: str
    type: str
    payload: Dict[str, Any] = field(default_factory=dict)
    status: str = TaskStatus.PENDING.value
    retry: int = 0
    max_retry: int = 3
    stage: str = ""
    leased_by: str = ""
    lease_expires_seq: int = 0
    error: str = ""
    created_seq: int = 0
