# -*- coding: utf-8 -*-
"""第 5 章 LLM Profiling：实体 / 关系 key-value 画像与索引键。

演示机制
--------
1. 语料导入后，``engine.entity_kv`` / ``engine.relation_kv`` 中画像键、画像描述长度；
2. ``VectorStorage`` 中 entity / relation / chunk 三类向量条数；
3. 对照真实侧画像 KV 键形态：实体画像键为实体名、关系画像键为关系键，chunk 索引键
   为 chunk_id。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 画像 KV 写入：``lightrag/operate.py`` 实体 / 关系画像写入 KVStorage；
- 向量分桶：``lightrag/kg/`` 各 VectorStorage 后端（PGVector / Milvus / Qdrant /
  OpenSearch 等），chunk 向量与实体 / 关系向量分桶写入；
- 真实侧默认后端：KV=JsonKVStorage、向量=NanoVectorDBStorage、图=NetworkXStorage、
  文档状态=JsonDocStatusStorage（``lightrag/lightrag.py``）。

口径说明：mini 画像与向量全部在内存，进程结束即丢失；描述长度为字符口径，非 token。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S


def main() -> None:
    engine, _ = S.build_engine()
    stats = engine.astats()

    print(S.section("5.1 实体画像 KV（engine.entity_kv）"))
    entity_keys = engine.entity_kv.keys()
    print(S.kv("entity_profile_count", len(entity_keys)))
    print(S.kv("entity_keys", entity_keys))
    desc_lengths = {name: len(engine.entity_kv.get(name)["description"]) for name in entity_keys}
    print(S.kv("entity_description_lengths", desc_lengths))
    sample_key = entity_keys[0]
    print(S.kv("sample_entity_profile", engine.entity_kv.get(sample_key)))

    print(S.section("5.2 关系画像 KV（engine.relation_kv）"))
    relation_keys = engine.relation_kv.keys()
    print(S.kv("relation_profile_count", len(relation_keys)))
    print(S.kv("relation_keys", relation_keys))
    print(S.kv("sample_relation_profile", engine.relation_kv.get(relation_keys[0])))

    print(S.section("5.3 向量存储分桶条数（engine.vector）"))
    print(S.kv("vector_stats", engine.vector.stats()))
    print(S.kv("vector_total", stats["vectors"]))
    print(S.kv("chunk_vector_count", engine.vector.count("chunk")))
    print(S.kv("entity_vector_count", engine.vector.count("entity")))
    print(S.kv("relation_vector_count", engine.vector.count("relation")))

    print(S.section("5.4 真实侧画像键形态口径"))
    print(S.kv("entity_key", "实体画像 KV 键 = <entity_name>（规范化后的实体名）"))
    print(S.kv("relation_key", "关系画像 KV 键 = src->tgt（规范化端点后的有向关系键）"))
    print(S.kv("chunk_key", "chunk 索引键 = chunk_id（chk-0001…，对应真实侧 chunk 记录 id）"))
    print(S.kv("default_backends", "KV=JsonKVStorage；向量=NanoVectorDBStorage；图=NetworkXStorage；文档状态=JsonDocStatusStorage"))


if __name__ == "__main__":
    main()
