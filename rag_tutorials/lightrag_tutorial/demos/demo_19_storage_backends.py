# -*- coding: utf-8 -*-
"""第 19 章 存储后端选型 —— 后端组合矩阵、一致性规则与 mini 四存储写入一致性。

演示机制
--------
1. 静态枚举矩阵：KV / GRAPH / VECTOR / DOC_STATUS / CONFIG 五类后端枚举名与个数；
2. 一致性规则校验：配置存储排除 Redis、Chroma 不进向量枚举、废弃后端映射、默认后端组合；
3. mini 侧四类存储同时写入后的计数一致性断言。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 后端枚举：``lightrag/kg/__init__.py`` L1-52（STORAGE_IMPLEMENTATIONS 五类名单）；
- 废弃映射：``lightrag/kg/__init__.py`` L75-81（DEPRECATED_STORAGES）；
- 默认后端：``lightrag/lightrag.py`` L890-899（KV/向量/图/文档状态四类默认实现）；
- 编排与镜像：``docker-compose.yml``（1 服务）、``docker-compose-full.yml``（8 服务 + 7 命名卷）。

口径边界：本案例不联网、不运行真实 lightrag；枚举名与默认值来自只读源码实测口径
（``_work/CORPUS.md`` §2/§3/§4），mini 侧计数来自离线可运行的 ``mini_lightrag``。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, section, kv, stat_line  # noqa: E402

# ───────────────────────────── 真实侧枚举（静态，源码实测口径） ─────────────────────────────

KV_STORAGE = [
    "JsonKVStorage",
    "RedisKVStorage",
    "PGKVStorage",
    "MongoKVStorage",
    "OpenSearchKVStorage",
]
GRAPH_STORAGE = [
    "NetworkXStorage",
    "Neo4JStorage",
    "PGGraphStorage",
    "PGTableGraphStorage",
    "MongoGraphStorage",
    "MemgraphStorage",
    "OpenSearchGraphStorage",
]
VECTOR_STORAGE = [
    "NoopVectorDBStorage",
    "NanoVectorDBStorage",
    "MilvusVectorDBStorage",
    "PGVectorStorage",
    "FaissVectorDBStorage",
    "QdrantVectorDBStorage",
    "MongoVectorDBStorage",
    "OpenSearchVectorDBStorage",
]
DOC_STATUS_STORAGE = [
    "JsonDocStatusStorage",
    "RedisDocStatusStorage",
    "PGDocStatusStorage",
    "MongoDocStatusStorage",
    "OpenSearchDocStatusStorage",
]
CONFIG_STORAGE = [
    "JsonKVStorage",
    "MongoKVStorage",
    "PGKVStorage",
    "OpenSearchKVStorage",
]

#: 废弃后端映射（旧名 → 新名），源码 lightrag/kg/__init__.py L75-81。
DEPRECATED_STORAGES = {
    "RedisKVStorage": "PGKVStorage",
    "RedisDocStatusStorage": "PGDocStatusStorage",
    "PGGraphStorage": "PGTableGraphStorage",
}

#: 真实侧四类业务存储默认实现（lightrag/lightrag.py L890-899）。
DEFAULT_BACKENDS = {
    "kv": "JsonKVStorage",
    "vector": "NanoVectorDBStorage",
    "graph": "NetworkXStorage",
    "doc_status": "JsonDocStatusStorage",
}


def main() -> None:
    print(section("19.1 五类后端枚举矩阵（真实仓库实测口径）"))
    matrix = {
        "kv": {"count": len(KV_STORAGE), "names": KV_STORAGE},
        "graph": {"count": len(GRAPH_STORAGE), "names": GRAPH_STORAGE},
        "vector": {"count": len(VECTOR_STORAGE), "names": VECTOR_STORAGE},
        "doc_status": {"count": len(DOC_STATUS_STORAGE), "names": DOC_STATUS_STORAGE},
        "config": {"count": len(CONFIG_STORAGE), "names": CONFIG_STORAGE},
    }
    print(kv("backend_matrix", matrix))
    print(kv("total_count", {"kv": 5, "graph": 7, "vector": 8, "doc_status": 5, "config": 4}))

    print(section("19.2 一致性规则校验"))
    rules = {
        "config_storage_excludes_redis": "RedisKVStorage" not in CONFIG_STORAGE,
        "chroma_not_in_vector_enum": "ChromaVectorDBStorage" not in VECTOR_STORAGE,
        "redis_kv_deprecated_mapped": DEPRECATED_STORAGES["RedisKVStorage"] == "PGKVStorage",
        "redis_doc_status_deprecated_mapped": DEPRECATED_STORAGES["RedisDocStatusStorage"] == "PGDocStatusStorage",
        "pg_graph_deprecated_mapped": DEPRECATED_STORAGES["PGGraphStorage"] == "PGTableGraphStorage",
        "default_kv_is_json": DEFAULT_BACKENDS["kv"] == "JsonKVStorage",
        "default_vector_is_nano": DEFAULT_BACKENDS["vector"] == "NanoVectorDBStorage",
        "default_graph_is_networkx": DEFAULT_BACKENDS["graph"] == "NetworkXStorage",
        "default_doc_status_is_json": DEFAULT_BACKENDS["doc_status"] == "JsonDocStatusStorage",
    }
    for name, ok in rules.items():
        print(kv(name, ok))
    print(kv("rules_passed", sum(rules.values())))

    print(section("19.3 真实侧编排与镜像事实（静态口径）"))
    print(kv("compose_services", {"compose": 1, "compose_full": 8, "named_volumes": 7}))
    print(kv("compose_full_services", [
        "lightrag", "vllm-embed", "vllm-rerank", "postgres", "neo4j",
        "milvus", "milvus-etcd", "milvus-minio",
    ]))
    print(kv("dockerfile_full_extras", ["api", "offline", "observability", "spacy", "cairosvg"]))
    print(kv("dockerfile_lite_extras", ["api", "hf-tokenizer", "observability"]))
    print(kv("lite_notes", "lite 不装 spaCy 模型、不带 cairosvg/libcairo2，但保留前端构建阶段与 API"))

    print(section("19.4 mini 侧四存储写入一致性"))
    engine, stats = build_engine()
    print(stat_line(engine))
    astats = engine.astats()
    consistency = {
        "documents_match": astats["documents"] == stats.documents == 4,
        "chunks_match": astats["chunks"] == stats.chunks == 4,
        "entities_graph_eq_kv": len(engine.graph.nodes) == astats["entity_kv"] == 13,
        "relations_graph_eq_kv": len(engine.graph.edges) == astats["relation_kv"] == 11,
        "vectors_count": astats["vectors"] == 28,
    }
    for name, ok in consistency.items():
        print(kv(name, ok))
    print(kv("consistency_passed", sum(consistency.values())))


if __name__ == "__main__":
    main()
