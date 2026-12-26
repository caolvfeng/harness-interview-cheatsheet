"""纯函数式 API 路由与作业队列（教学镜像，不依赖网络 / FastAPI）。

真实源码锚点
------------
- 真实 LightRAG 服务端在 ``lightrag/api/lightrag_server.py`` 与 ``routers/``：
  文档插入 / 删除、查询、流式查询、健康检查等 HTTP 路由；文档导入走后台作业
  队列，Job 状态在数据库 / 内存中流转。

mini 简化点
-----------
- ``handle_request`` 是纯函数：输入 ``(method, path, body)``，输出 ``(status,
  payload_dict)``，不启动 socket；作业队列用内存字典 + FIFO 列表，状态确定性可断言。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .errors import NotFoundError, ValidationError
from .pipeline import LightRAGEngine
from .types import QueryParam


class JobStatus(str, Enum):
    """作业状态枚举。"""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


@dataclass
class Job:
    """后台作业记录。

    Attributes:
        id: 作业编号 ``job-N``。
        doc_id: 关联文档编号。
        kind: 作业类别（``insert`` / ``delete`` / ``query``）。
        status: 当前状态（``JobStatus``）。
        created_seq: 创建序号（与 id 对齐）。
        error: 失败原因。
    """

    id: str
    doc_id: str
    kind: str
    status: JobStatus = JobStatus.PENDING
    created_seq: int = 0
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "doc_id": self.doc_id,
            "kind": self.kind,
            "status": self.status.value,
            "created_seq": self.created_seq,
            "error": self.error,
        }


class JobQueue:
    """内存 FIFO 作业队列。"""

    def __init__(self) -> None:
        self._jobs: Dict[str, Job] = {}
        self._seq: int = 0

    def enqueue(self, doc_id: str, kind: str) -> Job:
        """入队一个 pending 作业，分配 ``job-N`` 编号。"""
        self._seq += 1
        job = Job(
            id=f"job-{self._seq}",
            doc_id=doc_id,
            kind=kind,
            status=JobStatus.PENDING,
            created_seq=self._seq,
        )
        self._jobs[job.id] = job
        return job

    def next(self) -> Optional[Job]:
        """取出队首 pending 作业并置 processing；无作业返回 ``None``。"""
        # 按创建序号升序取队首。
        for job_id in sorted(self._jobs, key=lambda j: self._jobs[j].created_seq):
            job = self._jobs[job_id]
            if job.status == JobStatus.PENDING:
                job.status = JobStatus.PROCESSING
                return job
        return None

    def complete(self, job_id: str) -> Job:
        """作业完成；不存在抛 ``NotFoundError``。"""
        job = self._require(job_id)
        job.status = JobStatus.COMPLETED
        job.error = None
        return job

    def fail(self, job_id: str, error: str) -> Job:
        """作业失败并记录原因。"""
        job = self._require(job_id)
        job.status = JobStatus.FAILED
        job.error = error
        return job

    def cancel(self, job_id: str) -> Job:
        """取消作业（仅 pending / processing 可取消）。"""
        job = self._require(job_id)
        if job.status in (JobStatus.PENDING, JobStatus.PROCESSING):
            job.status = JobStatus.CANCELED
        return job

    def status(self, job_id: str) -> Job:
        """读取作业状态；不存在抛 ``NotFoundError``。"""
        return self._require(job_id)

    def list(self, status: Optional[JobStatus] = None) -> List[Dict[str, Any]]:
        """列出作业（按创建序号排序），可按状态过滤。"""
        # 返回字典副本序列。
        jobs = sorted(self._jobs.values(), key=lambda j: j.created_seq)
        if status is not None:
            target = JobStatus(status)
            jobs = [j for j in jobs if j.status == target]
        return [j.to_dict() for j in jobs]

    def _require(self, job_id: str) -> Job:
        job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"job not found: {job_id}")
        return job

    def count(self) -> int:
        """作业总数。"""
        return len(self._jobs)


class Workspace:
    """工作区：隔离一套引擎与作业队列（对应真实侧多 workspace 配置）。"""

    def __init__(self, name: str, engine: Optional[LightRAGEngine] = None) -> None:
        self.name: str = name
        self.engine: LightRAGEngine = engine or LightRAGEngine()
        self.queue: JobQueue = JobQueue()

    def stats(self) -> Dict[str, Any]:
        """工作区统计快照。"""
        return {"workspace": self.name, "engine": self.engine.astats(), "jobs": self.queue.count()}


#: 路由表（method, 路径模式），讲义按名对照真实侧 routers。
ROUTES: List[Tuple[str, str]] = [
    ("GET", "/health"),
    ("POST", "/documents"),
    ("GET", "/documents"),
    ("DELETE", "/documents/:id"),
    ("POST", "/query"),
    ("POST", "/query/stream"),
]


def list_routes() -> List[Tuple[str, str]]:
    """返回路由表副本（方法, 路径模式），教学 / 自测用。"""
    return list(ROUTES)


def _match_path(pattern: str, path: str) -> Optional[Dict[str, str]]:
    """简单路径匹配：``:id`` 段捕获为参数。"""
    pattern_parts = pattern.strip("/").split("/")
    path_parts = path.strip("/").split("/")
    if len(pattern_parts) != len(path_parts):
        return None
    params: Dict[str, str] = {}
    for p_part, a_part in zip(pattern_parts, path_parts):
        if p_part.startswith(":"):
            params[p_part[1:]] = a_part
        elif p_part != a_part:
            return None
    return params


def handle_request(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    workspace: Optional[Workspace] = None,
) -> Tuple[int, Dict[str, Any]]:
    """分发一次请求，返回 ``(http_status, payload_dict)``。

    对应真实侧 FastAPI 路由分发；mini 不校验鉴权 / 限流，只做路径匹配与
    业务调用，异常由调用方捕获并映射为错误响应。
    """
    ws = workspace or Workspace("default")
    method = method.upper()
    body = dict(body or {})

    if method == "GET" and path == "/health":
        return 200, {"status": "ok", "workspace": ws.name}

    if method == "POST" and path == "/documents":
        job = ws.queue.enqueue(doc_id=str(body.get("doc_id", "")), kind="insert")
        docs = body.get("documents", [])
        if not docs and body.get("text"):
            docs = [{"doc_id": body.get("doc_id"), "text": body["text"]}]
        stats = ws.engine.insert(docs)
        ws.queue.complete(job.id)
        return 201, {"job": job.to_dict(), "stats": stats.__dict__}

    if method == "GET" and path == "/documents":
        return 200, {"documents": ws.engine.docstatus.summary()}

    if method == "DELETE" and _match_path("/documents/:id", path):
        doc_id = _match_path("/documents/:id", path)["id"]
        removed = ws.engine.delete_doc(doc_id)
        return 200, {"deleted": removed}

    if method == "POST" and path == "/query":
        param = QueryParam(**body.get("param", {})) if body.get("param") else QueryParam()
        result = ws.engine.query(str(body.get("query", "")), param)
        return 200, {
            "answer": result.answer,
            "mode": result.mode,
            "sources": result.sources,
            "insufficient": result.insufficient,
            "cost": result.cost.__dict__,
        }

    if method == "POST" and path == "/query/stream":
        result = ws.engine.query(str(body.get("query", "")), QueryParam())
        return 200, {
            "stream": False,
            "chunks": [e.text for e in result.context.contexts],
            "answer": result.answer,
        }

    return 404, {"code": "not_found", "message": f"route not found: {method} {path}"}
