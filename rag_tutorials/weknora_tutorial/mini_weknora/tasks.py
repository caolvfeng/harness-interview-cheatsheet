"""异步任务队列与五阶段摄取管线。

真实源码锚点
------------
- 队列：真实侧 ``internal/application/repository/task_queue.go``（pending ops 仓储 +
  dead letter），asynq 用于任务调度；任务状态见 ``internal/types/task.go#L636-L643``。
- 摄取管线：上传 → DocReader 解析 → 分块 → 嵌入 → 向量化入库 → 发布，
  对应 ``internal/application/service/knowledge_process.go``。

mini 简化点
-----------
- 队列驻留内存：claim / heartbeat / ack / fail / 租约过期回收；时钟可注入保证确定性。
- 五阶段任一失败按 max_retry 重试；超限进入 dead。
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from .chunker import ChunkConfig, chunk_document
from .docreader import parse_document
from .embedding import HashEmbedding
from .entities import TaskStage
from .errors import NotFoundError, ValidationError
from .index import HybridIndex, IndexRecord
from .store import MemoryStore

#: 摄取管线五阶段。
STAGES: tuple[str, ...] = (
    TaskStage.PARSE.value,
    TaskStage.CHUNK.value,
    TaskStage.EMBED.value,
    TaskStage.INDEX.value,
    TaskStage.PUBLISH.value,
)


class TaskQueue:
    """内存任务队列：优先级、租约、重试、死信。"""

    def __init__(
        self,
        workers: int = 4,
        max_retry: int = 3,
        lease_seconds: int = 60,
        clock: Optional[Callable[[], int]] = None,
    ) -> None:
        self.workers = workers
        self.max_retry = max_retry
        self.lease_seconds = lease_seconds
        self._clock = clock
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._seq = 0

    def _now(self) -> int:
        if self._clock is not None:
            return int(self._clock())
        return len(self._tasks)

    def enqueue(self, type: str, payload: Dict[str, Any], priority: int = 0) -> str:
        self._seq += 1
        task_id = f"task-{self._seq}"
        self._tasks[task_id] = {
            "id": task_id,
            "type": type,
            "payload": dict(payload),
            "status": "pending",
            "retry": 0,
            "priority": priority,
            "leased_by": "",
            "lease_expires": 0,
            "error": "",
        }
        return task_id

    def claim(self, worker: str) -> Optional[Dict[str, Any]]:
        pending = [t for t in self._tasks.values() if t["status"] == "pending"]
        pending.sort(key=lambda t: (-t["priority"], t["id"]))
        if not pending:
            return None
        task = pending[0]
        task["status"] = "processing"
        task["leased_by"] = worker
        task["lease_expires"] = self._now() + self.lease_seconds
        return dict(task)

    def heartbeat(self, task_id: str) -> None:
        task = self._get(task_id)
        if task["status"] != "processing":
            raise NotFoundError(f"task {task_id} is not processing")
        task["lease_expires"] = self._now() + self.lease_seconds

    def ack(self, task_id: str) -> None:
        task = self._get(task_id)
        task["status"] = "completed"
        task["leased_by"] = ""

    def fail(self, task_id: str, error: str) -> None:
        task = self._get(task_id)
        task["retry"] += 1
        task["error"] = error
        if task["retry"] >= self.max_retry:
            task["status"] = "dead"
        else:
            task["status"] = "retrying"
            task["leased_by"] = ""
            task["lease_expires"] = 0

    def reclaim_expired(self) -> List[str]:
        """回收租约过期的 processing 任务，回到 pending。返回被回收的 task id。"""
        now = self._now()
        reclaimed: List[str] = []
        for task in self._tasks.values():
            if task["status"] == "processing" and task["lease_expires"] < now:
                task["status"] = "pending"
                task["leased_by"] = ""
                reclaimed.append(task["id"])
        return reclaimed

    def snapshot(self) -> List[Dict[str, Any]]:
        return [dict(t) for t in sorted(self._tasks.values(), key=lambda t: t["id"])]

    def _get(self, task_id: str) -> Dict[str, Any]:
        task = self._tasks.get(task_id)
        if task is None:
            raise NotFoundError(f"task {task_id} not found")
        return task


def run_ingest(
    store: MemoryStore,
    queue: TaskQueue,
    tenant_id: str,
    kb_id: str,
    name: str,
    content: str,
    index: Optional[HybridIndex] = None,
    embedder: Optional[HashEmbedding] = None,
    chunk_config: Optional[ChunkConfig] = None,
) -> Dict[str, Any]:
    """五阶段摄取：parse → chunk → embed → index → publish。

    每阶段的中间产物在返回结果里可见；阶段失败抛 ValidationError（由上层入队重试）。
    """
    index = index or HybridIndex()
    embedder = embedder or HashEmbedding()
    chunk_config = chunk_config or ChunkConfig()

    # 每次摄取都新建自己的 Knowledge（文档），不复用 KB 内上一篇的 knowledge_id。
    knowledge = store.create_knowledge(tenant_id, kb_id, name, source_type="upload")
    knowledge_id = knowledge.id

    # 1. parse
    parsed = parse_document(name, content)
    if parsed.error:
        raise ValidationError(f"parse stage failed: {parsed.error}")

    # 2. chunk
    chunks = chunk_document(parsed, chunk_config, tenant_id, kb_id, knowledge_id)
    if not chunks:
        raise ValidationError("chunk stage produced no chunks")

    # 3. embed + 4. index
    records: List[IndexRecord] = []
    for chunk in chunks:
        vector = embedder.embed(chunk.index_text)
        records.append(IndexRecord(
            id=chunk.id,
            kb_id=kb_id,
            tenant_id=tenant_id,
            vector=vector,
            text=chunk.content,
            metadata={"knowledge_id": knowledge_id, "heading_path": chunk.heading_path},
            parent_id=chunk.parent_id,
        ))
    index.add(records)

    # 5. publish：把 chunk 落 store
    for chunk in chunks:
        store.add_chunk(chunk)

    return {
        "stages": list(STAGES),
        "knowledge_id": knowledge_id,
        "chunks": len(chunks),
        "tables": len(parsed.tables),
        "images": len(parsed.images),
        "ocr_events": len(parsed.ocr_events),
    }
