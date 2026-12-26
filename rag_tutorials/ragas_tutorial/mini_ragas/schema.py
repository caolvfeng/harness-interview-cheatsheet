"""样本与数据集模型：单轮 / 多轮消息、EvaluationDataset 存取与列名对齐。

真实侧 ``src/ragas/dataset_schema.py``：SingleTurnSample L54-L97、
MultiTurnSample L100-L122、validate_user_input L124-L167、EvaluationDataset
L317-L405、to_jsonl/from_jsonl L288-L298；remap 方向见 validation.py L14-L20。
mini 用纯 dataclass + ``__post_init__`` 校验，不用 pydantic；只做 JSONL 序列化。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Union

from . import config
from .errors import MissingColumnError, ValidationError


class HumanMessage:
    """用户消息（多轮对话中的人侧发言）。"""

    role = "human"

    def __init__(self, content: str) -> None:
        self.content: str = str(content)

    def to_dict(self) -> Dict[str, Any]:
        return {"role": self.role, "content": self.content}

    def __repr__(self) -> str:  # pragma: no cover
        return f"HumanMessage(content={self.content!r})"


class AIMessage:
    """助手消息（可携带工具调用请求）。

    tool_calls: 每项 ``{"name", "args", "id"}``；无工具调用为 ``None``。
    """

    role = "assistant"

    def __init__(
        self,
        content: str,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        self.content: str = str(content)
        self.tool_calls: Optional[List[Dict[str, Any]]] = (
            list(tool_calls) if tool_calls else None
        )

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls is not None:
            payload["tool_calls"] = self.tool_calls
        return payload

    def __repr__(self) -> str:  # pragma: no cover
        return f"AIMessage(content={self.content!r}, tool_calls={self.tool_calls})"


class ToolMessage:
    """工具返回消息（只能跟在带 tool_calls 的 AIMessage 或另一个 ToolMessage 后）。"""

    role = "tool"

    def __init__(self, content: str, tool_call_id: str) -> None:
        self.content: str = str(content)
        self.tool_call_id: str = str(tool_call_id)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "tool_call_id": self.tool_call_id,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"ToolMessage(content={self.content!r}, tool_call_id={self.tool_call_id!r})"
        )


Message = Union[HumanMessage, AIMessage, ToolMessage]


@dataclass
class SingleTurnSample:
    """单轮评测样本：查询 + 检索上下文 + 模型回答 + 参考真值。

    除 ``user_input`` 外字段均可缺省，由指标 ``required_columns`` 决定必填；
    样本字段名是 ``rubrics``（不是 ``rubric``）。
    """

    user_input: Optional[str] = None
    retrieved_contexts: Optional[List[str]] = None
    reference_contexts: Optional[List[str]] = None
    reference_context_ids: Optional[List[str]] = None
    response: Optional[str] = None
    reference: Optional[str] = None
    rubrics: Optional[Dict[str, str]] = None
    persona_name: Optional[str] = None
    query_style: Optional[str] = None
    query_length: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典，剥除 None 字段。"""
        payload: Dict[str, Any] = {}
        for name in (
            "user_input", "retrieved_contexts", "reference_contexts",
            "reference_context_ids", "response", "reference", "rubrics",
            "persona_name", "query_style", "query_length",
        ):
            value = getattr(self, name)
            if value is not None:
                payload[name] = value
        return payload

    def get(self, column: str) -> Any:
        """按列名取值；取不到返回 ``None``。"""
        return getattr(self, column, None)


@dataclass
class MultiTurnSample:
    """多轮评测样本：消息序列 + 参考工具调用 / 参考主题。

    user_input 必填；ToolMessage 次序有硬校验（见 ``validate_user_input``）。
    """

    user_input: List[Message]
    reference: Optional[str] = None
    reference_tool_calls: Optional[List[Dict[str, Any]]] = None
    rubrics: Optional[Dict[str, str]] = None
    reference_topics: Optional[List[str]] = None

    def __post_init__(self) -> None:
        self.validate_user_input(self.user_input)

    @staticmethod
    def validate_user_input(messages: List[Message]) -> None:
        """校验消息类型与 ToolMessage 次序（口径同真实侧 L124-L167）。

        - 每条必须是 HumanMessage / AIMessage / ToolMessage；
        - ToolMessage 前必须已出现 AIMessage；
        - ToolMessage 只能跟在带 tool_calls 的 AIMessage 或另一个 ToolMessage 后。
        """
        if not isinstance(messages, list):
            raise ValidationError(
                "MultiTurnSample.user_input must be a list of messages"
            )
        seen_assistant = False
        for index, message in enumerate(messages):
            if isinstance(message, HumanMessage):
                continue
            if isinstance(message, AIMessage):
                seen_assistant = True
                continue
            if isinstance(message, ToolMessage):
                if not seen_assistant:
                    raise ValidationError(
                        f"ToolMessage cannot appear before any AIMessage (position {index})"
                    )
                previous = messages[index - 1]
                prev_ok = isinstance(previous, ToolMessage) or (
                    isinstance(previous, AIMessage) and previous.tool_calls is not None
                )
                if not prev_ok:
                    raise ValidationError(
                        f"ToolMessage must follow an AIMessage with tool_calls "
                        f"or another ToolMessage (position {index})"
                    )
                continue
            raise ValidationError(
                f"unsupported message type at position {index}: {type(message).__name__}"
            )

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典；消息展开为 dict 列表。"""
        payload: Dict[str, Any] = {
            "user_input": [m.to_dict() for m in self.user_input],
        }
        for name in ("reference", "reference_tool_calls", "rubrics", "reference_topics"):
            value = getattr(self, name)
            if value is not None:
                payload[name] = value
        return payload

    def get(self, column: str) -> Any:
        return getattr(self, column, None)

    @property
    def response(self) -> str:
        """多轮样本最终助手回答（取最后一条 AIMessage 文本）。"""
        for message in reversed(self.user_input):
            if isinstance(message, AIMessage):
                return message.content
        return ""

    @property
    def tool_calls(self) -> List[Dict[str, Any]]:
        """样本中实际发生的全部工具调用（按消息顺序展开）。"""
        calls: List[Dict[str, Any]] = []
        for message in self.user_input:
            if isinstance(message, AIMessage) and message.tool_calls:
                calls.extend(message.tool_calls)
        return calls


Sample = Union[SingleTurnSample, MultiTurnSample]


def _message_from_dict(raw: Dict[str, Any]) -> Message:
    """把字典消息还原为消息对象（``from_list`` / ``from_jsonl`` 用）。"""
    role = raw.get("role")
    if role == "human":
        return HumanMessage(content=str(raw.get("content", "")))
    if role == "assistant":
        return AIMessage(content=str(raw.get("content", "")), tool_calls=raw.get("tool_calls"))
    if role == "tool":
        return ToolMessage(
            content=str(raw.get("content", "")),
            tool_call_id=str(raw.get("tool_call_id", "")),
        )
    raise ValidationError(f"unsupported message role: {role!r}")


def convert_v1_to_v2(row: Dict[str, Any]) -> Dict[str, Any]:
    """v1 旧列名转 v2 标准列名（question/contexts/answer/ground_truth）。"""
    converted = dict(row)
    for old, new in config.REQUIRED_COLS_V1.items():
        if old in converted and new not in converted:
            converted[new] = converted.pop(old)
    return converted


class EvaluationDataset:
    """评测数据集：单 / 多轮样本混合容器，支持 JSONL 存取与列名映射。

    对应真实侧 ``dataset_schema.py#L317-L405``；mini 不持 HF Dataset / pandas，
    样本统一在内存列表。
    """

    def __init__(self, samples: Sequence[Sample], name: Optional[str] = None) -> None:
        self.samples: List[Sample] = list(samples)
        self.name: Optional[str] = name
        self._validate_homogeneous_types()

    @classmethod
    def from_list(
        cls,
        data: Sequence[Dict[str, Any]],
        name: Optional[str] = None,
    ) -> "EvaluationDataset":
        """从字典列表构造；按 ``user_input`` 是否为列表判定单 / 多轮。"""
        samples: List[Sample] = []
        for raw in data:
            row = convert_v1_to_v2(dict(raw))
            if isinstance(row.get("user_input"), list):
                messages = [_message_from_dict(item) for item in row["user_input"]]
                row.pop("user_input")
                samples.append(MultiTurnSample(user_input=messages, **row))
            else:
                samples.append(SingleTurnSample(**row))
        return cls(samples, name=name)

    def to_list(self) -> List[Dict[str, Any]]:
        """序列化为字典列表（剥除 None 字段）。"""
        return [sample.to_dict() for sample in self.samples]

    def to_jsonl(self, path: str) -> None:
        """逐行写 JSONL（真实侧 L288-L298 口径：``ensure_ascii=False``）。"""
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            for row in self.to_list():
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    @classmethod
    def from_jsonl(cls, path: str, name: Optional[str] = None) -> "EvaluationDataset":
        """从 JSONL 文件读回数据集；空文件返回空数据集。"""
        rows: List[Dict[str, Any]] = []
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return cls.from_list(rows, name=name)

    def remap_column_names(self, column_map: Dict[str, str]) -> None:
        """按 ``{标准列: 用户列名}`` 方向重命名字段（原地修改）。

        真实侧 validation.py L14-L20：入参方向是标准列 → 用户列名，内部反转
        后把用户列的值搬到标准列。
        """
        inverse = {user_col: std_col for std_col, user_col in column_map.items()}
        for sample in self.samples:
            row = sample.to_dict()
            for user_col, std_col in inverse.items():
                if user_col in row and std_col not in row:
                    setattr(sample, std_col, row.pop(user_col))
                elif user_col in row:
                    row.pop(user_col)

    def missing_columns(self, required: Sequence[str]) -> List[str]:
        """返回所有样本中取不到的必选列名并集。"""
        return [
            column
            for column in required
            if any(sample.get(column) is None for sample in self.samples)
        ]

    def validate(self, required_columns: Sequence[str]) -> None:
        """校验必选列齐全；缺列抛 ``MissingColumnError``（文案含列名）。"""
        missing = self.missing_columns(required_columns)
        if missing:
            raise MissingColumnError(missing)

    def _validate_homogeneous_types(self) -> None:
        """校验样本类型可被同一批指标处理（可混合单 / 多轮，但不可为空杂糅）。"""
        if not self.samples:
            return
        kinds = {type(s).__name__ for s in self.samples}
        if len(kinds) > 2:
            raise ValidationError(f"unexpected sample types in dataset: {sorted(kinds)}")

    def is_multi_turn(self) -> bool:
        """数据集是否纯多轮（含单轮样本时返回 ``False``）。"""
        return all(isinstance(s, MultiTurnSample) for s in self.samples)

    def append(self, sample: Sample) -> None:
        """追加样本并复检类型一致性。"""
        self.samples.append(sample)
        self._validate_homogeneous_types()

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: Union[int, slice]) -> Union[Sample, "EvaluationDataset"]:
        if isinstance(index, slice):
            return EvaluationDataset(self.samples[index], name=self.name)
        return self.samples[index]

    def __repr__(self) -> str:  # pragma: no cover
        return f"EvaluationDataset(n_samples={len(self.samples)}, name={self.name!r})"
