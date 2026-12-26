"""mini_haystack/datatypes.py —— Document / ChatMessage / GeneratedAnswer / StreamingChunk / Secret 等数据原语。

对齐真实 haystack 3.6.0 的：
- ``haystack.dataclasses.document.Document``（id 由内容哈希生成、to_dict(flatten=True) 把 meta 摊平）
- ``haystack.dataclasses.chat_message.ChatMessage``（role + 内容块列表 + tool_calls）
- ``haystack.dataclasses.answer.GeneratedAnswer``
- ``haystack.utils.auth.Secret``
mini 的简化：不实现 ByteStream 二进制字段的完整行为和 ImageContent/FileContent 多模态块，只保留文本 + 工具调用。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field, replace
from enum import Enum
from typing import Any


# ───────────────────────────── Document ─────────────────────────────

class Document:
    """与真实 ``haystack.Document`` 同字段、同 ID 算法（sha256）的轻量文档对象。

    字段：id / content / blob / meta / score / embedding / sparse_embedding / multivector_embedding。
    真实侧是 ``@dataclass``，mini 侧手写，但它们可互相替换的地方只在字段名与 to_dict 形状。
    """

    def __init__(
        self,
        content: str | None = None,
        *,
        id: str = "",
        blob: Any = None,
        meta: dict[str, Any] | None = None,
        score: float | None = None,
        embedding: list[float] | None = None,
        sparse_embedding: Any = None,
        multivector_embedding: list[list[float]] | None = None,
        **legacy: Any,
    ) -> None:
        # 真实侧用 _RemoveLegacyFields 元类静默丢弃 content_type/id_hash_keys/dataframe 等 1.x 字段，这里同样忽略
        if content is not None and not isinstance(content, str):
            raise ValueError("The `content` field must be a string or None.")
        if multivector_embedding:
            dim = len(multivector_embedding[0])
            if any(len(v) != dim for v in multivector_embedding):
                raise ValueError("All vectors in `multivector_embedding` must have the same length.")
        self.content = content
        self.blob = blob
        self.meta: dict[str, Any] = dict(meta) if meta else {}
        self.score = score
        self.embedding = list(embedding) if embedding is not None else None
        self.sparse_embedding = sparse_embedding
        self.multivector_embedding = multivector_embedding
        self.id = id or self._create_id()

    # —— 核心：ID 生成（与真实 haystack 3.6.0 Document._create_id 逐字符对齐）——
    def _create_id(self) -> str:
        text = self.content or None
        blob = getattr(self.blob, "data", None) if self.blob is not None else None
        mime_type = getattr(self.blob, "mime_type", None) if self.blob is not None else None
        meta = json.dumps(self.meta, sort_keys=True, default=str) if self.meta else "{}"
        embedding = self.embedding if self.embedding is not None else None
        sparse_embedding = self.sparse_embedding.to_dict() if self.sparse_embedding is not None else ""
        data = f"{text}{None}{blob!r}{mime_type}{meta}{embedding}{sparse_embedding}"
        if self.multivector_embedding is not None:
            data += str(self.multivector_embedding)
        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    def __repr__(self) -> str:
        fields = []
        if self.content is not None:
            fields.append(
                f"content: '{self.content}'" if len(self.content) < 100 else f"content: '{self.content[:100]}...'"
            )
        if len(self.meta) > 0:
            fields.append(f"meta: {self.meta}")
        if self.score is not None:
            fields.append(f"score: {self.score}")
        if self.embedding is not None:
            fields.append(f"embedding: vector of size {len(self.embedding)}")
        return f"{self.__class__.__name__}(id={self.id}, {', '.join(fields)})"

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return False
        return self.to_dict(flatten=False) == other.to_dict(flatten=False)  # type: ignore[union-attr]

    def _field_names(self) -> set[str]:
        return {"content_type", "id_hash_keys", "dataframe", "id", "content", "blob", "meta",
                "score", "embedding", "sparse_embedding", "multivector_embedding"}

    def to_dict(self, flatten: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id, "content": self.content, "blob": self.blob, "meta": dict(self.meta),
            "score": self.score, "embedding": list(self.embedding) if self.embedding is not None else None,
            "sparse_embedding": self.sparse_embedding, "multivector_embedding": self.multivector_embedding,
        }
        if not flatten:
            return data
        field_names = self._field_names()
        flattened_meta: dict[str, Any] = {}
        colliding_meta: dict[str, Any] = {}
        for key, value in data.pop("meta").items():
            if key in field_names:
                colliding_meta[key] = value
            else:
                flattened_meta[key] = value
        out = {**flattened_meta, **data}
        if colliding_meta:
            out["meta"] = colliding_meta
        return out

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Document":
        field_names = {"id", "content", "blob", "meta", "score", "embedding", "sparse_embedding",
                       "multivector_embedding", "content_type", "id_hash_keys", "dataframe"}
        field_data: dict[str, Any] = {}
        flattened_meta: dict[str, Any] = {}
        for key, value in data.items():
            if key == "meta":
                continue
            if key in field_names:
                field_data[key] = value
            else:
                flattened_meta[key] = value
        nested = data.get("meta") or {}
        return cls(**field_data, meta={**nested, **flattened_meta})

    @property
    def content_type(self) -> str:
        if self.content is not None:
            return "text"
        raise ValueError("Content is not set.")


# ───────────────────────────── ChatMessage ─────────────────────────────

class ChatRole(str, Enum):
    USER = "user"
    SYSTEM = "system"
    ASSISTANT = "assistant"
    TOOL = "tool"

    @staticmethod
    def from_str(string: str) -> "ChatRole":
        mapping = {e.value: e for e in ChatRole}
        if string not in mapping:
            raise ValueError(f"Unknown chat role '{string}'. Supported roles are: {list(mapping.keys())}")
        return mapping[string]


@dataclass
class TextContent:
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TextContent":
        return cls(**data)


@dataclass
class ToolCall:
    tool_name: str
    arguments: dict[str, Any]
    id: str | None = None
    extra: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolCall":
        return cls(**data)


@dataclass
class ToolCallResult:
    result: Any
    origin: ToolCall
    error: bool = False

    def to_dict(self) -> dict[str, Any]:
        origin = self.origin.to_dict() if isinstance(self.origin, ToolCall) else self.origin
        return {"result": self.result, "origin": origin, "error": self.error}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ToolCallResult":
        origin = data["origin"]
        if isinstance(origin, dict):
            origin = ToolCall.from_dict(origin)
        return cls(result=data["result"], origin=origin, error=data.get("error", False))


class ChatMessage:
    """role + 内容块列表。内容块可以是 TextContent / ToolCall / ToolCallResult。"""

    def __init__(
        self,
        _role: ChatRole,
        _content: list[Any],
        _meta: dict[str, Any] | None = None,
        _name: str | None = None,
    ) -> None:
        self._role = _role
        self._content = list(_content)
        self._meta = dict(_meta) if _meta else {}
        self._name = _name

    # —— 只读属性 ——
    @property
    def role(self) -> ChatRole:
        return self._role

    @property
    def meta(self) -> dict[str, Any]:
        return self._meta

    @property
    def name(self) -> str | None:
        return self._name

    @property
    def texts(self) -> list[str]:
        return [c.text for c in self._content if isinstance(c, TextContent)]

    @property
    def text(self) -> str | None:
        texts = self.texts
        return "".join(texts) if texts else None

    @property
    def tool_calls(self) -> list[ToolCall]:
        return [c for c in self._content if isinstance(c, ToolCall)]

    @property
    def tool_call(self) -> ToolCall | None:
        calls = self.tool_calls
        return calls[0] if calls else None

    @property
    def tool_call_results(self) -> list[ToolCallResult]:
        return [c for c in self._content if isinstance(c, ToolCallResult)]

    @property
    def tool_call_result(self) -> ToolCallResult | None:
        results = self.tool_call_results
        return results[0] if results else None

    def is_from(self, role: ChatRole | str) -> bool:
        if isinstance(role, str):
            role = ChatRole.from_str(role)
        return self._role == role

    # —— 构造器（名字对齐真实 haystack）——
    @classmethod
    def from_user(cls, text: str | None = None, meta: dict[str, Any] | None = None, name: str | None = None) -> "ChatMessage":
        if text is None:
            raise ValueError("Either text or content_parts must be provided.")
        return cls(ChatRole.USER, [TextContent(text=text)], meta or {}, name)

    @classmethod
    def from_system(cls, text: str, meta: dict[str, Any] | None = None, name: str | None = None) -> "ChatMessage":
        return cls(ChatRole.SYSTEM, [TextContent(text=text)], meta or {}, name)

    @classmethod
    def from_assistant(
        cls,
        text: str | None = None,
        meta: dict[str, Any] | None = None,
        name: str | None = None,
        tool_calls: list[ToolCall] | None = None,
    ) -> "ChatMessage":
        content: list[Any] = []
        if text is not None:
            content.append(TextContent(text=text))
        if tool_calls:
            content.extend(tool_calls)
        return cls(ChatRole.ASSISTANT, content, meta or {}, name)

    @classmethod
    def from_tool(
        cls,
        tool_result: Any,
        origin: ToolCall,
        error: bool = False,
        meta: dict[str, Any] | None = None,
    ) -> "ChatMessage":
        return cls(ChatRole.TOOL, [ToolCallResult(result=tool_result, origin=origin, error=error)], meta or {})

    def to_dict(self) -> dict[str, Any]:
        """与真实 haystack 3.6.0 ChatMessage.to_dict 同形：{role, meta, name, content[]}。
        内容块序列化：文本 → {"text": ...}；工具调用 → {"tool_call": {...}}；工具结果 → {"tool_call_result": {...}}。
        """
        content: list[dict[str, Any]] = []
        for c in self._content:
            if isinstance(c, TextContent):
                content.append({"text": c.text})
            elif isinstance(c, ToolCall):
                content.append({"tool_call": c.to_dict()})
            elif isinstance(c, ToolCallResult):
                content.append({"tool_call_result": c.to_dict()})
            else:  # pragma: no cover - 仅用于兜底
                content.append({"text": str(c)})
        return {
            "role": self._role.value,
            "meta": dict(self._meta),
            "name": self._name,
            "content": content,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatMessage":
        if "role" not in data:
            raise KeyError("role")
        role = ChatRole.from_str(data["role"])
        content: list[Any] = []
        for item in data.get("content", []):
            if "tool_call" in item:
                content.append(ToolCall.from_dict(item["tool_call"]))
            elif "tool_call_result" in item:
                content.append(ToolCallResult.from_dict(item["tool_call_result"]))
            elif "text" in item:
                content.append(TextContent(text=item["text"]))
        return cls(role, content, data.get("meta") or {}, data.get("name"))

    def __repr__(self) -> str:
        parts = []
        if self.text:
            parts.append(f"text={self.text!r}")
        if self.tool_calls:
            parts.append(f"tool_calls={self.tool_calls}")
        if self.tool_call_results:
            parts.append(f"tool_call_results={self.tool_call_results}")
        return f"ChatMessage(_role={self._role.value}, _content=[{', '.join(parts)}], _name={self._name})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ChatMessage):
            return False
        return self.to_dict() == other.to_dict()


# ───────────────────────────── GeneratedAnswer ─────────────────────────────

@dataclass
class GeneratedAnswer:
    """AnswerBuilder 的输出：答案文本 + query + 被引用文档 + meta（含 referenced_documents 等）。"""

    data: str
    query: str
    documents: list[Document] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        meta = dict(self.meta)
        all_messages = meta.get("all_messages")
        if all_messages and isinstance(all_messages[0], ChatMessage):
            meta = {**meta, "all_messages": [m.to_dict() for m in all_messages]}
        return {
            "data": self.data,
            "query": self.query,
            "documents": [d.to_dict(flatten=False) for d in self.documents],
            "meta": meta,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GeneratedAnswer":
        docs = [Document.from_dict(d) for d in data.get("documents", [])]
        meta = dict(data.get("meta", {}))
        if (all_messages := meta.get("all_messages")) and isinstance(all_messages[0], dict):
            meta["all_messages"] = [ChatMessage.from_dict(m) for m in all_messages]
        return cls(data=data["data"], query=data["query"], documents=docs, meta=meta)


# ───────────────────────────── StreamingChunk ─────────────────────────────

@dataclass
class StreamingChunk:
    content: str
    meta: dict[str, Any] = field(default_factory=dict)
    index: int = 0
    start: bool = False
    tool_calls: list[Any] = field(default_factory=list)
    finish_reason: str | None = None


# ───────────────────────────── Secret ─────────────────────────────

@dataclass(frozen=True)
class Secret:
    """与 haystack.utils.auth.Secret 同形状的秘密值：不把明文写进 to_dict()。"""

    env_var: str | None = None
    strict: bool = True
    _token: Any = field(default=None, repr=False)

    @classmethod
    def from_env_var(cls, env_var: str, strict: bool = True) -> "Secret":
        if not env_var or not isinstance(env_var, str):
            raise ValueError("env_var must be a non-empty string.")
        return cls(env_var=env_var, strict=strict)

    @classmethod
    def from_token(cls, token: Any, strict: bool = True) -> "Secret":
        return cls(_token=token, strict=strict)

    def resolve_value(self) -> Any:
        import os

        if self._token is not None:
            return self._token
        if self.env_var is None:
            raise ValueError("Secret is not set.")
        value = os.environ.get(self.env_var)
        if value is None and self.strict:
            raise ValueError(f"None of the following authentication environment variables are set: {self.env_var}")
        return value

    def to_dict(self) -> dict[str, Any]:
        if self.env_var is None:
            raise ValueError("Cannot serialize token-based secret. Use an alternative secret type like environment variables.")
        return {"type": "env_var", "env_vars": [self.env_var], "strict": self.strict}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Secret":
        if data.get("type") != "env_var":
            raise ValueError(f"Unsupported secret type: {data.get('type')}")
        env_vars = data.get("env_vars") or []
        return cls(env_var=env_vars[0] if env_vars else None, strict=data.get("strict", True))


def replace_document(doc: Document, **changes: Any) -> Document:
    """Document 的浅拷贝替换（对应 dataclasses.replace）。"""
    fields = {
        "id": doc.id, "content": doc.content, "blob": doc.blob, "meta": dict(doc.meta),
        "score": doc.score, "embedding": doc.embedding, "sparse_embedding": doc.sparse_embedding,
        "multivector_embedding": doc.multivector_embedding,
    }
    fields.update(changes)
    # 显式传入的 id 即使是空串也尊重调用方；未改 id 时保持原 id
    new_id = fields.pop("id")
    out = Document(**fields)
    if new_id and new_id != doc.id:
        out.id = new_id
    elif new_id == doc.id:
        out.id = doc.id
    return out