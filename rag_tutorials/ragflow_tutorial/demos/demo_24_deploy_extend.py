# -*- coding: utf-8 -*-
"""第 24 章 部署与扩展 —— 真实 RAGFlow 部署组件静态表、mini 模块到 Go 包映射表、后端可替换演示。

真实锚点：internal/engine（文档引擎后端抽象）、internal/ingestion（摄取队列）、
internal/service（业务与模型驱动）；commit 229eb4dc。
端口均来自 docs/administrator/setup/configuration.md 与 admin_service.md；未核实到的端口不写。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import MemoryDB, MemoryDocEngine, chunk_document, parse_document

# 静态表 (a)：真实 RAGFlow 部署组件（端口为 docs 核实值）
DEPLOY_COMPONENTS = [
    {"component": "Nginx（Web 入口）", "role": "公共 HTTP/HTTPS 入口，托管 Web UI 并转发 API", "port": "80 / 443（SVR_WEB_HTTP_PORT / HTTPS_PORT 默认）", "source": "configuration.md"},
    {"component": "Go API server", "role": "业务 API：检索、对话、知识库、文档管理", "port": "9380（SVR_HTTP_PORT）", "source": "admin_service.md；configuration.md"},
    {"component": "Go Admin Service", "role": "管理 API、/healthz 健康检查、服务注册表", "port": "9381（ADMIN_SVR_HTTP_PORT）", "source": "admin_service.md；configuration.md"},
    {"component": "MySQL", "role": "业务元数据：dataset / document / tenant / model", "port": "3306（MYSQL_PORT）", "source": "configuration.md"},
    {"component": "Kvrocks", "role": "Redis 兼容缓存：签名密钥、租约、分布式锁、媒体缓存", "port": "6379（KVROCKS_PORT）", "source": "configuration.md"},
    {"component": "NATS JetStream", "role": "消息队列：Go 服务间摄取任务与异步事件", "port": "客户端 4222；监控 8222", "source": "configuration.md"},
    {"component": "文档引擎（ES 默认）", "role": "分块向量 + 全文索引召回；可切换 Infinity / OpenSearch", "port": "ES 1200、Kibana 6601；Infinity/OpenSearch 端口未核实不写", "source": "configuration.md；develop/switch_doc_engine.md"},
    {"component": "MinIO", "role": "对象存储：原始文件与解析产物", "port": "API 9000；Console 9001", "source": "configuration.md"},
    {"component": "ClickHouse", "role": "分析与观测数据存储（可选）", "port": "TCP 9900；HTTP 8123", "source": "configuration.md"},
]

# 静态表 (b)：17 个 mini 模块 → 真实 Go 包映射
MODULE_MAP = [
    ("errors.py", "internal/handler、internal/service 错误类型；internal/common 错误定义"),
    ("entities.py", "internal/entity（dataset.go / document.go / tenant.go / model.go）"),
    ("repo.py", "internal/dao（GORM 仓储）；internal/service 访问层"),
    ("queue.py", "internal/ingestion（broker/租约/心跳/重试/回收）；internal/common/constants.go:38-44"),
    ("deepdoc.py", "internal/deepdoc；internal/parser/parser"),
    ("chunker.py", "internal/parser/splitter；internal/parser/chunk"),
    ("embedding.py", "internal/service 模型驱动；向量索引在 internal/engine"),
    ("docengine.py", "internal/engine（Infinity / ES / OpenSearch 后端抽象）"),
    ("retrieval.py", "internal/rag（多路召回、RRF、rerank、阈值过滤）"),
    ("llm.py", "internal/service 模型驱动（OpenAI 兼容 / SSE 流式）"),
    ("knowledge.py", "internal/agentic_rag（GraphRAG）；摄取管线 RAPTOR 层级编译"),
    ("dialog.py", "internal/service（会话、检索组装、prompt、reference、拒答）"),
    ("workflow.py", "internal/agent/canvas；internal/agent/component"),
    ("agent.py", "internal/agent（工具循环/规划/证据）；internal/mcp"),
    ("security.py", "internal/permission；internal/handler 上传校验；internal/common/http.go SSRF"),
    ("evalmetrics.py", "internal/observability 与评测脚本"),
    ("__init__.py", "Python 包入口 re-export；无对应 Go 包"),
]


class HitCountingEngine(MemoryDocEngine):
    """后端可替换演示：继承 MemoryDocEngine，额外累计检索调用次数与命中条数。

    真实侧等价于在 internal/engine 抽象上切换 Infinity / ES / OpenSearch；
    mini 通过子类化同一 DocEngine 接口演示「后端可替换、行为可叠加」。
    """

    def __init__(self) -> None:
        super().__init__()
        self.search_calls = 0
        self.total_hits = 0
        self._trail: list[dict] = []

    def search(self, query, kb_ids=None, top_k=8, mode="hybrid", **kwargs):
        hits = super().search(query, kb_ids=kb_ids, top_k=top_k, mode=mode, **kwargs)
        self.search_calls += 1
        self.total_hits += len(hits)
        self._trail.append({"query": query, "mode": mode, "hits": len(hits)})
        return hits

    def stats(self) -> dict:
        base = super().stats()
        base["search_calls"] = self.search_calls
        base["total_hits"] = self.total_hits
        base["trail"] = sorted(self._trail, key=lambda item: item["query"])
        return base


def demo_deploy_table() -> None:
    print(S.section("24.1 真实 RAGFlow 部署组件与角色（端口为 docs 核实值）"))
    for row in DEPLOY_COMPONENTS:
        print(S.kv("component", row))


def demo_module_map() -> None:
    print(S.section("24.2 mini_ragflow 17 个模块 → 真实 Go 包映射"))
    for mini, go_pkg in MODULE_MAP:
        print(S.kv("mapping", {"mini_module": mini, "go_package": go_pkg}))


def demo_swap_backend() -> None:
    print(S.section("24.3 后端可替换：HitCountingEngine 子类包装 MemoryDocEngine"))
    db = MemoryDB()
    engine = HitCountingEngine()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "成本知识库")
    items = [
        ("d_harness", "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。"),
        ("d_alum", "材料选型：铝合金冲压件比钢板件轻 30%，材料单价高 20%。"),
    ]
    for name, content in items:
        doc = db.add_document(kb.id, tenant.id, name, content)
        chunks = chunk_document(doc, parse_document(content))
        db.add_chunks(kb.id, doc.id, chunks)
        engine.index_chunks(chunks)
    for query in ["铜价 线束", "铝合金 轻量化"]:
        engine.search(query, [kb.id], top_k=3)
    print(S.kv("engine_stats", engine.stats()))


def main() -> None:
    demo_deploy_table()
    demo_module_map()
    demo_swap_backend()


if __name__ == "__main__":
    main()
