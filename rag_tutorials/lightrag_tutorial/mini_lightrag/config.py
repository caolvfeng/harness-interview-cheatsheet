"""配置对象：角色模型映射、workspace、分块与并发默认值。

真实源码锚点
------------
- 真实 LightRAG 配置在 ``lightrag/config_anchor.py`` / ``config_shards.py`` /
  ``config_store.py``，``config.ini.example`` 提供默认值；角色模型、workspace、
  分块参数、并发上限都可按环境覆盖。

mini 简化点
-----------
- 配置为纯数据对象；``from_dict`` 做键与取值校验，非法值抛 ``ValidationError``；
  默认值与真实侧常见口径对齐，但不读取 ini / 环境变量。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .errors import ValidationError
from .extract import ENTITY_TYPES

#: 默认异步并发上限（对应真实侧 ``MAX_ASYNC`` / 并发节流配置）。
MAX_ASYNC: int = 4

#: 可识别的配置键（``from_dict`` 拒绝未知键）。
_KNOWN_KEYS = {
    "workspace",
    "chunk_strategy",
    "chunk_size",
    "chunk_overlap",
    "gleaning",
    "max_async",
    "entity_types",
    "role_models",
}


@dataclass
class Config:
    """引擎配置。

    Attributes:
        workspace: 工作区名称（多租户 / 多项目隔离用）。
        chunk_strategy: 分块策略（见 ``chunker.STRATEGIES``）。
        chunk_size: 分块大小。
        chunk_overlap: 分块重叠。
        gleaning: 抽取补抽轮次。
        max_async: 并发上限（mini 不实际并发，仅记账口径）。
        entity_types: 候选实体类型。
        role_models: 角色 → 模型标签映射。
    """

    workspace: str = "default"
    chunk_strategy: str = "fix"
    chunk_size: int = 1200
    chunk_overlap: int = 100
    gleaning: int = 1
    max_async: int = MAX_ASYNC
    entity_types: List[str] = field(default_factory=lambda: list(ENTITY_TYPES))
    role_models: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> None:
        """校验取值合法性，失败抛 ``ValidationError``（固定文案口径）。"""
        if self.chunk_size <= 0:
            raise ValidationError("chunk_size must be positive")
        if self.chunk_overlap >= self.chunk_size:
            raise ValidationError("overlap must be smaller than chunk_size")
        if self.gleaning < 0:
            raise ValidationError("gleaning must be non-negative")
        if self.max_async <= 0:
            raise ValidationError("max_async must be positive")
        if not self.workspace.strip():
            raise ValidationError("workspace must not be empty")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        """从字典构造配置；未知键或非法取值抛 ``ValidationError``。"""
        unknown = sorted(set(data) - _KNOWN_KEYS)
        if unknown:
            raise ValidationError(f"unknown config key: {unknown[0]}")
        # 字段逐一下载入数据类。
        config = cls(
            workspace=str(data.get("workspace", "default")),
            chunk_strategy=str(data.get("chunk_strategy", "fix")),
            chunk_size=int(data.get("chunk_size", 1200)),
            chunk_overlap=int(data.get("chunk_overlap", 100)),
            gleaning=int(data.get("gleaning", 1)),
            max_async=int(data.get("max_async", MAX_ASYNC)),
            entity_types=list(data.get("entity_types", list(ENTITY_TYPES))),
            role_models=dict(data.get("role_models", {})),
        )
        config.validate()
        return config

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（键排序）。"""
        return {
            "workspace": self.workspace,
            "chunk_strategy": self.chunk_strategy,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "gleaning": self.gleaning,
            "max_async": self.max_async,
            "entity_types": list(self.entity_types),
            "role_models": dict(sorted(self.role_models.items())),
        }


def default_config() -> Config:
    """返回默认配置实例（教学工厂函数）。"""
    return Config()
