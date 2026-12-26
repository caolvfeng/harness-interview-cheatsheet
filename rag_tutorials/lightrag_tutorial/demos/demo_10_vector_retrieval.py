# -*- coding: utf-8 -*-
"""第 10 章 向量检索路径：chunk 语义召回 —— HashEmbedding 确定性向量、余弦相似度、
VectorStorage 的 top_k 与阈值过滤。

演示机制（mini_lightrag）
-------------------------
- ``HashEmbedding``：词项 n-gram 哈希分桶的 64 维确定性向量；同一段文本两次嵌入逐分量一致；
- ``cosine``：余弦相似度四舍五入到 6 位小数；
- ``VectorStorage.query``：chunk 向量按余弦降序召回，``min_score`` 阈值调高后命中数单调减少。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- chunk 向量召回：``lightrag/operate.py``（chunk 向量检索分支）；
- 向量后端注册表：``lightrag/kg/__init__.py``（NanoVectorDB / PGVector / Milvus / Qdrant / OpenSearch 等）；
- 默认常量：``lightrag/constants.py``（``DEFAULT_CHUNK_TOP_K=20``、``DEFAULT_COSINE_THRESHOLD=0.2``）。

口径边界
--------
mini 向量来自词哈希，不表达真实语义；本案例所有分数均为 mini 教学估算，不可与真实
embedding 模型的余弦值直接比较。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, kv, section
from mini_lightrag import EMBEDDING_DIM, cosine, embed
from mini_lightrag.vectorstore import KIND_CHUNK


def main() -> None:
    engine, stats = build_engine()

    print(section("10.1 HashEmbedding：维度、确定性与自相似度"))
    text_a = "华南冷链专线连接广州与深圳"
    vec_a1 = embed(text_a)
    vec_a2 = embed(text_a)
    print(kv("dim", EMBEDDING_DIM))
    print(kv("vector_len", len(vec_a1)))
    print(kv("same_text_reproducible", vec_a1 == vec_a2))
    print(kv("self_cosine", cosine(vec_a1, vec_a1)))
    vec_b = embed("自动分拣线处理十二万件包裹")
    print(kv("cross_cosine_ab", cosine(vec_a1, vec_b)))
    print(kv("empty_vector_cosine", cosine([], [])))

    print(section("10.2 chunk 向量召回：top3 编号与分数（min_score=0.0）"))
    query = "冷链专线 冷藏车厢 温控范围"
    hits = engine.vector.query(query, top_k=3, kind=KIND_CHUNK, threshold=0.0)
    print(kv("query", query))
    print(kv("top3", [{"id": h["id"], "score": h["score"], "doc_id": h["payload"].get("doc_id")} for h in hits]))

    print(section("10.3 阈值调高后命中数变化（top_k=10）"))
    for threshold in (0.0, 0.3, 0.5, 0.7):
        scored = engine.vector.query(query, top_k=10, kind=KIND_CHUNK, threshold=threshold)
        print(kv(f"min_score={threshold}", {"hits": len(scored), "top_scores": [h["score"] for h in scored]}))

    print(section("10.4 真实侧口径对照（只读锚点，未运行真实模型）"))
    print(kv("real_chunk_top_k", 20))
    print(kv("real_entity_relation_top_k", 40))
    print(kv("real_cosine_threshold_default", 0.2))
    print(kv("note", "mini 阈值默认 0.0；真实侧阈值由各 vdb 实例 cosine_better_than_threshold 配置读取"))


if __name__ == "__main__":
    main()
