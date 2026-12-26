"""模型 provider 目录、模型注册表、脚本化聊天模型、失败回退路由。

真实源码锚点
------------
- Provider 注册表：``internal/models/providers/builtin.go#L9-L39`` 的 ``Builtins()``，
  返回 31 家；单家定义见 ``internal/models/providers/<vendor>.go`` 的 ``Definition``。
- 模型类型：``internal/types`` 下 ModelType（chat/embedding/rerank/asr/vision）。
- 失败回退与用量统计对应 ``internal/application/service/model.go``。

mini 简化点
-----------
- provider 只保留 id/name/kinds；不维护真实 base_url、凭据、模型清单。
- ``ScriptedChatModel`` 是确定性回答器：吃 prompt 产出固定风格文本，``stream`` 分段产出。
- ``ModelRouter`` 按 kind 选模型，失败自动切 failover 链下一个，并累计用量回调。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .errors import NotFoundError, ValidationError

#: 模型能力类型。
MODEL_KINDS: Tuple[str, ...] = ("chat", "embedding", "rerank", "asr", "vision")


#: 31 家 provider（与 ``builtin.go`` Builtins() 顺序一致；kinds 为教学标注）。
PROVIDERS: List[Dict[str, Any]] = [
    {"id": "aliyun", "name": "Alibaba Cloud DashScope", "kinds": ["chat", "embedding", "vision"]},
    {"id": "anthropic", "name": "Anthropic", "kinds": ["chat"]},
    {"id": "azure_openai", "name": "Azure OpenAI", "kinds": ["chat", "vision"]},
    {"id": "cohere", "name": "Cohere", "kinds": ["rerank", "embedding"]},
    {"id": "deepseek", "name": "DeepSeek", "kinds": ["chat"]},
    {"id": "gemini", "name": "Google Gemini", "kinds": ["chat", "embedding", "vision"]},
    {"id": "generic", "name": "Custom (OpenAI-compatible)", "kinds": ["chat", "embedding"]},
    {"id": "gpustack", "name": "GPUStack", "kinds": ["chat", "embedding"]},
    {"id": "huggingface_tei", "name": "Hugging Face TEI", "kinds": ["embedding", "rerank"]},
    {"id": "hunyuan", "name": "Tencent Hunyuan", "kinds": ["chat", "embedding"]},
    {"id": "jina", "name": "Jina AI", "kinds": ["embedding", "rerank"]},
    {"id": "litellm", "name": "LiteLLM", "kinds": ["chat", "embedding"]},
    {"id": "lkeap", "name": "Tencent Cloud LKEAP", "kinds": ["chat", "rerank"]},
    {"id": "longcat", "name": "LongCat AI", "kinds": ["chat"]},
    {"id": "mimo", "name": "Xiaomi MiMo", "kinds": ["chat"]},
    {"id": "minimax", "name": "MiniMax", "kinds": ["chat"]},
    {"id": "modelscope", "name": "ModelScope", "kinds": ["chat", "embedding"]},
    {"id": "moonshot", "name": "Moonshot AI", "kinds": ["chat"]},
    {"id": "novita", "name": "Novita AI", "kinds": ["chat"]},
    {"id": "nvidia", "name": "NVIDIA", "kinds": ["chat", "embedding"]},
    {"id": "openai", "name": "OpenAI", "kinds": ["chat", "embedding", "vision"]},
    {"id": "openrouter", "name": "OpenRouter", "kinds": ["chat"]},
    {"id": "pinecone", "name": "Pinecone", "kinds": ["embedding"]},
    {"id": "qianfan", "name": "Baidu Qianfan", "kinds": ["chat", "embedding"]},
    {"id": "qiniu", "name": "Qiniu Cloud", "kinds": ["chat", "embedding"]},
    {"id": "requesty", "name": "Requesty", "kinds": ["chat"]},
    {"id": "runcrate", "name": "Runcrate", "kinds": ["chat"]},
    {"id": "siliconflow", "name": "SiliconFlow", "kinds": ["chat", "embedding", "rerank"]},
    {"id": "volcengine", "name": "Volcengine Ark", "kinds": ["chat", "embedding"]},
    {"id": "weknoracloud", "name": "WeKnora Cloud", "kinds": ["chat"]},
    {"id": "zhipu", "name": "Zhipu BigModel", "kinds": ["chat", "embedding"]},
]

PROVIDER_COUNT = len(PROVIDERS)


@dataclass
class _ModelEntry:
    kind: str
    name: str
    provider: str
    model_id: str
    model_obj: Any = None


class ModelRegistry:
    """按 kind/name 登记可用模型实例。"""

    def __init__(self) -> None:
        self._entries: Dict[Tuple[str, str], _ModelEntry] = {}

    def register(self, kind: str, name: str, provider: str = "", model_id: str = "", model_obj: Any = None) -> None:
        if kind not in MODEL_KINDS:
            raise ValidationError(f"unknown model kind: {kind}")
        self._entries[(kind, name)] = _ModelEntry(kind, name, provider, model_id, model_obj)

    def get(self, kind: str, name: Optional[str] = None) -> Any:
        if name is None:
            for entry in self._entries.values():
                if entry.kind == kind:
                    return entry.model_obj
            raise NotFoundError(f"no model registered for kind {kind}")
        entry = self._entries.get((kind, name))
        if entry is None:
            raise NotFoundError(f"model {name} not found")
        return entry.model_obj

    def list(self, kind: Optional[str] = None) -> List[Dict[str, str]]:
        out: List[Dict[str, str]] = []
        for entry in self._entries.values():
            if kind is None or entry.kind == kind:
                out.append({"kind": entry.kind, "name": entry.name, "provider": entry.provider})
        return out


class ScriptedChatModel:
    """确定性脚本聊天模型：回答由 prompt 中的证据拼装，不调用真实 LLM。

    Args:
        name: 模型名（仅标识）。
        prefix: 回答前缀；stream 时按句切分产出。
    """

    def __init__(self, name: str = "scripted-chat", prefix: str = "基于检索到的资料：") -> None:
        self.name = name
        self.prefix = prefix

    def respond(self, prompt: str, evidence: List[str] | None = None) -> str:
        evidence = evidence or []
        if evidence:
            body = " ".join(evidence)
            return f"{self.prefix}{body}"
        return "未在知识库中找到可支撑回答的资料。"

    def stream(self, prompt: str, evidence: List[str] | None = None) -> Iterator[str]:
        """逐段产出回答（模拟流式 token）。"""
        answer = self.respond(prompt, evidence)
        for segment in answer.split("。"):
            if segment:
                yield segment + "。"


class ModelRouter:
    """按 kind 选择模型，支持 failover 链与用量累计。"""

    def __init__(
        self,
        registry: ModelRegistry,
        failover: Optional[Dict[str, List[str]]] = None,
        on_usage: Optional[Callable[[str, str, int], None]] = None,
    ) -> None:
        self._registry = registry
        self._failover: Dict[str, List[str]] = dict(failover or {})
        self._on_usage = on_usage
        self.usage: Dict[Tuple[str, str], int] = {}

    def call(self, kind: str, prompt: str, evidence: List[str] | None = None) -> str:
        chain = self._failover.get(kind) or self._default_chain(kind)
        last_error: Optional[Exception] = None
        for model_name in chain:
            try:
                model = self._registry.get(kind, model_name)
                answer = model.respond(prompt, evidence)
                self._bump(kind, model_name, len(prompt) + len(answer))
                return answer
            except Exception as exc:  # noqa: BLE001 - failover 捕获后切下一个
                last_error = exc
                continue
        raise ValidationError(f"all failover models for kind {kind} failed: {last_error}")

    def _default_chain(self, kind: str) -> List[str]:
        return [entry["name"] for entry in self._registry.list(kind=kind)]

    def _bump(self, kind: str, model_name: str, tokens: int) -> None:
        self.usage[(kind, model_name)] = self.usage.get((kind, model_name), 0) + tokens
        if self._on_usage:
            self._on_usage(kind, model_name, tokens)
