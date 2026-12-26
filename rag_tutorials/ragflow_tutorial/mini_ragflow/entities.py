# -*- coding: utf-8 -*-
"""mini_ragflow.entities —— 领域对象与枚举。

真实侧领域实体在 Go 服务 `internal/entity`（dataset.go / document.go / conversation.go /
tenant.go / model.go 等）；状态枚举与解析器类型常量见 `internal/entity/dataset.go:52-79`。
本模块 dataclass 字段名与真实 API 字段对齐，便于讲义做字段级对照。
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

FIXED_TIME = "2026-01-01T00:00:00"


def new_id(prefix: str, seq: int) -> str:
    """生成确定性主键：``{prefix}-{seq:04d}``（如 ``kb-0001``）。"""
    return f"{prefix}-{seq:04d}"


class TaskStatus(str, Enum):
    """文档/分块任务状态（真实来源 `internal/entity/dataset.go:73-78`）。

    - UNSTART="0" 未开始；RUNNING="1" 解析中；CANCEL="2" 已取消；
      DONE="3" 完成；FAIL="4" 失败。真实另有 Schedule="5"，mini 状态机未建模。
    """

    UNSTART = "0"
    RUNNING = "1"
    CANCEL = "2"
    DONE = "3"
    FAIL = "4"


class ParserType(str, Enum):
    """解析器/分块模板类型（真实来源 `internal/entity/dataset.go:53-66`）。

    真实全集还含 ``general`` 与 ``knowledge_graph``，mini 未建模；
    注意演示文稿真实字符串为 ``presentation``，不是 ``present``。
    """

    NAIVE = "naive"
    QA = "qa"
    MANUAL = "manual"
    TABLE = "table"
    PAPER = "paper"
    BOOK = "book"
    LAWS = "laws"
    ONE = "one"
    PRESENTATION = "presentation"
    PICTURE = "picture"
    AUDIO = "audio"
    EMAIL = "email"


def parser_type_value(name: str) -> str:
    """把外部传入的 parser 名归一为真实取值；不支持时抛 ``ValidationError``。"""
    from .errors import ValidationError

    for member in ParserType:
        if member.value == name:
            return member.value
    raise ValidationError(f"unknown parser type: {name}")


@dataclass
class Knowledgebase:
    """知识库（dataset）。真实侧字段对应 `internal/entity/dataset.go`。"""

    id: str
    tenant_id: str
    name: str
    description: str = ""
    chunk_method: str = "naive"
    parser_config: dict[str, Any] = field(default_factory=dict)
    embedding_model: str = "bge-m3@local"
    doc_num: int = 0
    chunk_num: int = 0
    token_num: int = 0
    create_time: str = FIXED_TIME


@dataclass
class Document:
    """文档。真实侧字段对应 `internal/entity/document.go`。"""

    id: str
    kb_id: str
    tenant_id: str
    name: str
    type: str = "pdf"
    size: int = 0
    location: str = ""
    parser_id: str = "naive"
    parser_config: dict[str, Any] = field(default_factory=dict)
    status: str = TaskStatus.UNSTART.value
    chunk_count: int = 0
    token_count: int = 0
    progress: float = 0.0
    progress_msg: str = ""
    run: str = "0"
    create_time: str = FIXED_TIME


@dataclass
class Task:
    """摄取任务（解析/分块/索引的执行单元）。"""

    id: str
    doc_id: str
    task_type: str = ""
    from_page: int = 0
    to_page: int = 100000000
    priority: int = 0
    progress: float = 0.0
    progress_msg: str = ""
    retry_count: int = 0
    begin_at: Any = None
    digest: str = ""
    chunk_ids: list[str] = field(default_factory=list)
    status: str = TaskStatus.UNSTART.value


@dataclass
class Chunk:
    """分块。真实侧对应 `internal/entity/chunk.go`。"""

    id: str
    doc_id: str
    kb_id: str
    content: str
    content_with_weight: str = ""
    doc_name: str = ""
    page_num: int = 0
    positions: list[Any] = field(default_factory=list)
    tokens: int = 0
    weight: float = 0.0
    vector: list[float] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    title_path: str = ""
    available: bool = True


@dataclass
class Message:
    """对话消息：role/user|assistant|system，reference 为命中分块引用列表。"""

    role: str
    content: str
    reference: list[Any] = field(default_factory=list)


@dataclass
class Conversation:
    """会话（dialog 实例）。"""

    id: str
    tenant_id: str
    kb_ids: list[str] = field(default_factory=list)
    dialog_id: str = "default"
    messages: list[Message] = field(default_factory=list)
    variables: dict[str, Any] = field(default_factory=dict)
    create_time: str = FIXED_TIME


@dataclass
class ModelConfig:
    """模型注册配置（chat / embedding / rerank 等）。"""

    model_id: str
    provider: str
    model_name: str
    kind: str = "chat"
    api_key: str = ""
    base_url: str = ""
    version: str = "v1"
    enabled: bool = True

    def masked(self) -> str:
        """返回脱敏密钥：``sk-****abcd``（保留末 4 位，不足 4 位补星号）。"""
        key = self.api_key or ""
        tail = key[-4:] if len(key) >= 4 else key.rjust(4, "*")
        return f"sk-****{tail}"


@dataclass
class Tenant:
    """租户。真实侧对应 `internal/entity/tenant.go`。"""

    id: str
    name: str
    api_key: str
    created_at: str = FIXED_TIME
