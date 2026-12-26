# -*- coding: utf-8 -*-
"""第 18 章 API Server 与作业管理：路由表、请求分发、作业队列与 workspace 隔离。

演示机制（mini_lightrag）
-------------------------
- ``list_routes`` 路由表；``handle_request`` 对健康检查 / 文档插入 / 文档列表 / 查询 /
  流式查询 / 删除 / 未知路由的状态码与载荷摘要；
- ``JobQueue``：enqueue → next → complete / fail / cancel → list 全流程与状态计数；
- ``Workspace``：两个工作区的引擎统计与作业队列互不影响。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 服务端路由：``lightrag/api/lightrag_server.py`` 与 ``lightrag/api/routers/``（文档前缀
  ``/documents``；查询端点 ``/query``、``/query/stream``、``/query/data``；``/health``）；
- 后台作业：文档导入走队列，Job 状态在存储中流转；mini 用内存 FIFO 队列镜像。

口径边界
--------
mini ``handle_request`` 是纯函数分发，不监听端口、不处理鉴权 / 限流 / 中间件；异常由
调用方映射为状态码，对应真实侧 FastAPI 异常处理器。
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, extract_script, kv, section
from mini_lightrag import (
    JobQueue,
    LightRAGError,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
    Workspace,
    handle_request,
    list_routes,
    LLMRole,
    create_engine,
)


def call(method: str, path: str, body: dict | None = None, ws: Workspace | None = None):
    """分发请求；业务异常映射为 ``(status, {code, message})`` 教学响应。"""
    try:
        return handle_request(method, path, body, ws)
    except LightRAGError as exc:
        return exc.status, {"code": exc.code, "message": exc.message}


def main() -> None:
    print(section("18.1 路由表"))
    print(kv("routes", [{"method": m, "path": p} for m, p in list_routes()]))

    engine, _ = build_engine()
    ws_main = Workspace("main", engine=engine)

    print(section("18.2 正常请求：状态码与载荷摘要"))
    status, payload = call("GET", "/health", {}, ws_main)
    print(kv("GET /health", {"status": status, "payload": payload}))

    status, payload = call("GET", "/documents", {}, ws_main)
    print(kv("GET /documents", {"status": status, "docstatus": payload.get("documents")}))

    status, payload = call("POST", "/query", {"query": "冷链专线的温控与配送合同"}, ws_main)
    print(kv("POST /query", {"status": status, "mode": payload.get("mode"), "insufficient": payload.get("insufficient"),
                             "sources": len(payload.get("sources", [])), "answer": payload.get("answer")}))

    status, payload = call("POST", "/query/stream", {"query": "冷链专线的温控与配送合同"}, ws_main)
    print(kv("POST /query/stream", {"status": status, "stream": payload.get("stream"), "chunks": len(payload.get("chunks", []))}))

    status, payload = call("DELETE", "/documents/doc-d", {}, ws_main)
    print(kv("DELETE /documents/doc-d", {"status": status, "payload": payload}))

    spare_extract = extract_script() + ['{"entities": [], "relations": []}'] * 20
    post_llm = RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: spare_extract}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
        query=ScriptedLLM({LLMRole.QUERY: [""]}),
        vlm=ScriptedLLM({LLMRole.VLM: []}),
    )
    ws_post = Workspace("post", engine=create_engine(llm=post_llm))
    status, payload = call("POST", "/documents", {"doc_id": "doc-e", "text": "离线教学插入的第五篇文档"}, ws_post)
    print(kv("POST /documents", {"status": status, "job": payload.get("job"), "stats": payload.get("stats")}))

    print(section("18.3 错误请求：404 / 409 / 400 映射"))
    status, payload = call("GET", "/unknown", {}, ws_main)
    print(kv("GET /unknown", {"status": status, "payload": payload}))
    status, payload = call("DELETE", "/documents/doc-zzz", {}, ws_main)
    print(kv("DELETE 缺失文档", {"status": status, "payload": payload}))
    status, payload = call("POST", "/documents", {"doc_id": "doc-a", "text": "重复插入"}, ws_main)
    print(kv("POST 重复 doc_id", {"status": status, "payload": payload}))
    status, payload = call("POST", "/query", {"query": "x", "param": {"mode": "bypass"}}, ws_main)
    print(kv("POST 非法模式", {"status": status, "payload": payload}))

    print(section("18.4 JobQueue 全流程与状态计数"))
    queue = JobQueue()
    j1 = queue.enqueue("doc-x", "insert")
    j2 = queue.enqueue("doc-y", "delete")
    n1 = queue.next()
    queue.complete(j1.id)
    n2 = queue.next()
    queue.fail(j2.id, "parse error")
    j3 = queue.enqueue("doc-z", "insert")
    queue.cancel(j3.id)
    print(kv("next_calls", [n1.id, n2.id]))
    print(kv("jobs", queue.list()))
    print(kv("status_counts", dict(sorted(Counter(j["status"] for j in queue.list()).items()))))
    print(kv("failed_error", queue.status(j2.id).error))

    print(section("18.5 Workspace 隔离"))
    ws_b = Workspace("blank")
    print(kv("main_docs", ws_main.stats()["engine"]["documents"]))
    print(kv("blank_docs", ws_b.stats()["engine"]["documents"]))
    print(kv("main_jobs", ws_main.queue.count()))
    print(kv("blank_jobs", ws_b.queue.count()))
    print(kv("isolation", "两个 Workspace 各自持有引擎与 JobQueue，统计与作业互不影响"))


if __name__ == "__main__":
    main()
