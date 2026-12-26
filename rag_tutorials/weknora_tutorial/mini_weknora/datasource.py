"""外部数据源连接器与增量同步。

真实源码锚点
------------
- 连接器实现：``internal/datasource/connector/``（feishu/notion/yuque/dingtalk/gitlab/ima/rss 等）；
  调度：``internal/datasource/scheduler.go``、去重 / 游标见 ``connector.go``。
- 真实侧共 11 个连接器目录（confluence/nextcloud/seafile/wecomdrive 等）；
  mini 只镜像教程第 2 章点名的 7 类。

mini 简化点
-----------
- 不访问真实 API：``FakeConnector`` 按配置产出确定性条目，``cursor`` 为序号串。
- 同步语义：cursor 增量、按 id 去重、签名变化判更新、``deleted`` 标记传播删除。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .errors import ValidationError
from .store import MemoryStore

#: mini 镜像的 11 个真实落地连接器目录（``internal/datasource/connector/``）。
#: 另有 GitHub/GoogleDrive/OneDrive/WebCrawler/Slack/IMAP 等类型常量为未实现占位，
#: 未列入；PROJECT_SPEC 早期写的 7 类是计划简写，以实测 11 为准。
CONNECTORS: tuple[str, ...] = (
    "confluence", "dingtalk", "feishu", "gitlab", "ima",
    "nextcloud", "notion", "rss", "seafile", "wecomdrive", "yuque",
)


@dataclass
class ConnectorConfig:
    """连接器配置。"""

    kind: str
    name: str
    options: Dict[str, Any] = field(default_factory=dict)
    cursor: str = ""


@dataclass
class SyncResult:
    """单次同步结果。"""

    added: int = 0
    updated: int = 0
    skipped: int = 0
    deleted: int = 0
    new_cursor: str = ""


class FakeConnector:
    """确定性伪连接器：条目由 kind/name 派生，支持 since 增量与删除标记。"""

    def __init__(self, config: ConnectorConfig) -> None:
        # 教学 stub：对任意 kind 都可产出确定性条目；CONNECTORS 仅作已知落地清单。
        self.config = config
        total = int(config.options.get("total", 3))
        self._entries: List[Dict[str, Any]] = []
        for i in range(total):
            self._entries.append({
                "id": f"{config.kind}-{i + 1}",
                "title": f"{config.name} 条目 {i + 1}",
                "content": f"{config.name} 第 {i + 1} 条内容，来源 {config.kind}。",
                "signature": f"sig-{i + 1}",
                "deleted": i >= total - 1,  # 最后一条标记为已删除（演示删除传播）
            })

    def list_all(self) -> List[Dict[str, Any]]:
        return list(self._entries)

    def since(self, cursor: str) -> List[Dict[str, Any]]:
        """按游标（序号串）返回其后条目；空游标返回全部。"""
        if cursor == "":
            return list(self._entries)
        start = int(cursor)
        return self._entries[start:]


class SyncEngine:
    """同步引擎：对接 store 做增量摄取与删除传播。"""

    def __init__(self, store: MemoryStore, queue: Any = None) -> None:
        self.store = store
        self.queue = queue
        self._signatures: Dict[str, str] = {}

    def sync_once(self, tenant_id: str, kb_id: str, config: ConnectorConfig) -> SyncResult:
        result = SyncResult()
        connector = FakeConnector(config)
        existing = {k.source_ref: k for k in self.store.list_knowledge(tenant_id, kb_id)}
        entries = connector.since(config.cursor)
        last_idx = int(config.cursor) if config.cursor else 0
        for offset, entry in enumerate(entries):
            cursor_idx = last_idx + offset
            if entry["deleted"]:
                if entry["id"] in existing:
                    self.store.mark_knowledge_deleted(tenant_id, existing[entry["id"]].id)
                    result.deleted += 1
                else:
                    result.skipped += 1
                continue
            current = existing.get(entry["id"])
            if current is None:
                self.store.create_knowledge(
                    tenant_id, kb_id, entry["title"], source_type=config.kind, source_ref=entry["id"],
                )
                self._signatures[entry["id"]] = entry["signature"]
                result.added += 1
            elif self._signatures.get(entry["id"]) != entry["signature"]:
                self._signatures[entry["id"]] = entry["signature"]
                result.updated += 1
            else:
                result.skipped += 1
        result.new_cursor = str(last_idx + len(entries))
        return result
