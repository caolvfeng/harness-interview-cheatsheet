# -*- coding: utf-8 -*-
"""第 9 章 图检索路径：关键词 → 实体 → 一跳邻居 → 关系向量召回。

演示机制
--------
1. ``query.build_local_context``：low-level 关键词命中种子实体 → 一跳邻居 → 触边
   关系 → 相关 chunk；
2. ``query.build_global_context``：high-level 关键词命中关系主题；
3. 逐条打印上下文来源标签（entity / relation / chunk）与引用 id，观察图检索链路。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- local 检索路径：``lightrag/operate.py`` low-level 关键词 → 实体 → 一跳邻居；
- global 检索路径：``lightrag/operate.py`` high-level 关键词 → 关系主题；
- 向量召回：``lightrag/kg/`` 各 VectorStorage 后端按余弦相似度排序，阈值默认 0.2。

口径说明：mini 相似度为词覆盖计数 + 哈希向量余弦，不表达真实语义；阈值默认 0.0。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import QueryParam
from mini_lightrag.keywords import extract_keywords
from mini_lightrag.query import build_global_context, build_local_context


def _refs(entries, kind: str) -> list[str]:
    return sorted(e.ref_id for e in entries if e.kind.value == kind)


def main() -> None:
    engine, _ = S.build_engine()
    question = "华南冷链专线用什么车厢与温控设备"
    keywords = extract_keywords(question, engine.llm)
    param = QueryParam(mode="local", top_k=10)

    print(S.section("9.1 双级关键词（检索入口）"))
    print(S.kv("query", question))
    print(S.kv("high_level", keywords.high_level))
    print(S.kv("low_level", keywords.low_level))

    local = build_local_context(engine, keywords, param)
    print(S.section("9.2 local 路径：种子实体 → 一跳邻居 → 关系 → chunk"))
    seed = [e for e in local if e.kind.value == "entity" and e.score >= 1]
    neighbor = [e for e in local if e.kind.value == "entity" and e.score == 0.5]
    print(S.kv("seed_entities", _refs(seed, "entity")))
    print(S.kv("neighbor_entities", _refs(neighbor, "entity")))
    print(S.kv("relations", _refs(local, "relation")))
    print(S.kv("chunks", _refs(local, "chunk")))
    print(S.kv("context_kinds", [e.kind.value for e in local]))

    global_ctx = build_global_context(engine, keywords, param)
    print(S.section("9.3 global 路径：high-level 关键词 → 关系主题"))
    print(S.kv("relations", _refs(global_ctx, "relation")))
    print(S.kv("context_kinds", [e.kind.value for e in global_ctx]))

    print(S.section("9.4 图检索口径"))
    print(S.kv("default_top_k", "真实侧实体 / 关系 top_k=40，chunk top_k=20；余弦阈值默认 0.2"))
    print(S.kv("mix_note", "仅 mix 模式在 hybrid 之上再追加 naive chunk 向量召回；local / global / hybrid 不含 chunk 向量"))


if __name__ == "__main__":
    main()
