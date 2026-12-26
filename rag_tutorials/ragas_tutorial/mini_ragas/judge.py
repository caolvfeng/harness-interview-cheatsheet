"""Judge 与 Embedding 的脚本化 / 哈希化实现（mini 核心近似层）。

真实侧 judge 是 ``BaseRagasLLM`` / ``llm_factory("gpt-4o-mini")``，embedding
是 OpenAI ``text-embedding-3-small``；``TokenUsage`` 见 ``cost.py#L15-L28``。
mini 的 ``ScriptedJudge`` 不调模型，按 ``(role, key)`` 或序号出队脚本文本，
耗尽抛 ``JudgeScriptExhausted``；``HashEmbedding`` 用 token 哈希分桶生成确定性
向量，两次嵌入逐字节一致。数值只用于演示流程与回归，不代表真实 LLM 判定。
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import config
from .errors import JudgeScriptExhausted, ValidationError
from .utils import stable_hash, tokenize


class TokenUsage:
    """单模型 token 用量记录（对应真实侧 ``cost.py`` 的 ``TokenUsage``）。"""

    def __init__(self, input_tokens: int = 0, output_tokens: int = 0, model: str = "") -> None:
        self.input_tokens: int = int(input_tokens)
        self.output_tokens: int = int(output_tokens)
        self.model: str = model

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        """同模型相加；不同 model 抛 ``ValidationError``（真实侧 ValueError）。"""
        if self.model != other.model:
            raise ValidationError(
                f"cannot add token usage for different models: "
                f"{self.model!r} vs {other.model!r}"
            )
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.model,
        )

    @property
    def total_tokens(self) -> int:
        """输入 + 输出 token 总数。"""
        return self.input_tokens + self.output_tokens

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（快照 / 报告用）。"""
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "model": self.model,
            "total_tokens": self.total_tokens,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"TokenUsage(input_tokens={self.input_tokens}, "
            f"output_tokens={self.output_tokens}, model={self.model!r})"
        )


class ScriptedJudge:
    """按脚本出队的确定性 judge（对应真实侧 ``BaseRagasLLM.generate_text``）。

    脚本可为 ``{(role, key): [resp...]}``、``{role: [resp...]}`` 或位置列表。
    取值优先级：``(role, key)`` 队列 → ``key`` 角色桶 → ``role`` 桶 → 位置队列；
    全部耗尽抛 ``JudgeScriptExhausted``。
    """

    def __init__(
        self,
        script: Optional[Dict[Any, List[str]] | List[str]] = None,
        default_role: str = "default",
    ) -> None:
        self.default_role = default_role
        self.role_buckets: Dict[str, List[str]] = {}
        self.pair_buckets: Dict[Tuple[str, str], List[str]] = {}
        self.order: List[str] = []
        self.call_count = 0
        if isinstance(script, list):
            self.order = list(script)
        elif isinstance(script, dict):
            for key, value in script.items():
                if isinstance(key, tuple) and len(key) == 2:
                    self.pair_buckets[(str(key[0]), str(key[1]))] = list(value)
                else:
                    self.role_buckets[str(key)] = list(value)
        elif script is not None:
            raise ValidationError("script must be a dict or a list of strings")

    @staticmethod
    def _next_from(bucket: Optional[List[str]]) -> Optional[str]:
        """从队列弹出一条；空或不存在返回 ``None``。"""
        return bucket.pop(0) if bucket else None

    def generate(
        self,
        role: Optional[str] = None,
        key: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> str:
        """按角色 / 键取一条脚本响应；耗尽抛 ``JudgeScriptExhausted``。"""
        role = role or self.default_role
        self.call_count += 1
        if key is not None:
            hit = self._next_from(self.pair_buckets.get((role, str(key))))
            if hit is not None:
                return hit
            hit = self._next_from(self.role_buckets.get(str(key)))
            if hit is not None:
                return hit
        hit = self._next_from(self.role_buckets.get(role))
        if hit is not None:
            return hit
        hit = self._next_from(self.order)
        if hit is not None:
            return hit
        raise JudgeScriptExhausted(
            f"judge script exhausted: role={role!r}, key={key!r}, prompt={prompt!r}"
        )

    def respond(self, prompt: str, role: Optional[str] = None, key: Optional[str] = None) -> str:
        """``generate`` 的别名（对齐真实侧 ``generate_text`` 直觉）。"""
        return self.generate(role=role, key=key, prompt=prompt)

    def remaining(self, role: Optional[str] = None) -> int:
        """统计剩余脚本条数（教学断言用）。"""
        total = len(self.order)
        if role is not None:
            total += len(self.role_buckets.get(role, []))
        else:
            total += sum(len(q) for q in self.role_buckets.values())
            total += sum(len(q) for q in self.pair_buckets.values())
        return total


class HashEmbedding:
    """确定性哈希嵌入器：token 哈希分桶到固定维度向量（对应真实侧 Embedding）。

    同一文本两次嵌入逐字节一致；不联网、不依赖向量模型。
    """

    def __init__(self, dim: int = config.DEFAULT_EMBEDDING_DIM) -> None:
        if dim <= 0:
            raise ValidationError("embedding dim must be positive")
        self.dim = dim

    def embed(self, text: str) -> List[float]:
        """嵌入为定长向量（未归一化）；空文本返回全零向量。"""
        vector = [0.0] * self.dim
        for token in tokenize(text):
            vector[int(stable_hash(token, length=8), 16) % self.dim] += 1.0
        return vector

    def embed_query(self, text: str) -> List[float]:
        """查询嵌入（与 ``embed`` 同口径）。"""
        return self.embed(text)

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        """批量文档嵌入。"""
        return [self.embed(text) for text in texts]

    def aembed_query(self, text: str) -> List[float]:
        """异步别名（mini 不真起事件循环，返回同步结果）。"""
        return self.embed_query(text)

    def aembed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        """异步别名（mini 不真起事件循环，返回同步结果）。"""
        return self.embed_documents(texts)


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """两向量余弦 ∈ [0,1]；零向量返回 0.0；维度不一致抛 ``ValidationError``。"""
    if len(a) != len(b):
        raise ValidationError(f"cosine dimension mismatch: {len(a)} vs {len(b)}")
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
