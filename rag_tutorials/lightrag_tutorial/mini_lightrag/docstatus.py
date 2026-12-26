"""文档状态存储。

真实源码锚点
------------
- 真实 LightRAG 的文档状态在 ``DocStatusStorage`` 后端记录：pending / processing /
  processed / failed，增量更新与删除时据此判断文档是否已索引；生产后端可为
  PostgreSQL / MySQL / Redis。

mini 简化点
-----------
- 状态字典化；``failed`` 条目保留错误信息；状态枚举与真实侧一致。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .errors import NotFoundError
from .types import DocStatus


class DocStatusStorage:
    """文档状态表：doc_id → 状态记录。"""

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}

    def set_status(
        self,
        doc_id: str,
        status: DocStatus,
        error: Optional[str] = None,
    ) -> None:
        """写入 / 更新文档状态；``error`` 仅在 failed 时保留。"""
        self._records[doc_id] = {
            "doc_id": doc_id,
            "status": DocStatus(status).value,
            "error": error,
        }

    def get_status(self, doc_id: str) -> Dict[str, Any]:
        """读取状态；不存在抛 ``NotFoundError("document not found: <doc_id>")``。"""
        record = self._records.get(doc_id)
        if record is None:
            raise NotFoundError(f"document not found: {doc_id}")
        return dict(record)

    def list_by_status(self, status: DocStatus) -> List[str]:
        """返回给定状态的文档 id 列表（排序）。"""
        target = DocStatus(status).value
        return sorted(
            doc_id
            for doc_id, record in self._records.items()
            if record["status"] == target
        )

    def summary(self) -> Dict[str, int]:
        """各状态计数快照（键排序）。"""
        counts: Dict[str, int] = {s.value: 0 for s in DocStatus}
        for record in self._records.values():
            counts[record["status"]] += 1
        return dict(sorted(counts.items()))

    def delete(self, doc_id: str) -> None:
        """删除状态记录（删除一致性清理用）。"""
        self._records.pop(doc_id, None)

    def count(self) -> int:
        """文档条目数。"""
        return len(self._records)


def list_statuses() -> List[str]:
    """返回全部状态枚举值（排序，教学 / 测试用）。"""
    return sorted(s.value for s in DocStatus)
