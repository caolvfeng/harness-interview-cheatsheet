# -*- coding: utf-8 -*-
"""第零篇 0.4 一次抽取到一次查询走查 —— 单篇虚构物流文档走完分块 → 抽取 → 建图 →
画像 → naive / local 两种查询的最小全链路，打印摄入统计、上下文来源标签与成本记账。

演示机制（mini_lightrag 镜像）
----------------------------
1. ``pipeline.LightRAGEngine.insert``：分块 → EXTRACT 角色 LLM 抽取 → 归并建图 →
   实体 / 关系画像写 KV 与向量库；
2. ``query.run_query``：关键词抽取 → naive（仅 chunk 向量召回）/ local（low-level
   关键词 → 种子实体 → 一跳邻居 → 关系 + 相关片段）→ 上下文预算裁剪 → 生成。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照，不在本机运行）
--------------------------------------------------------------------------
- 插入主流程：``lightrag/lightrag.py`` 的 ``ainsert`` / ``insert``；
- 抽取与归并：``lightrag/operate.py`` 的 ``extract_entities`` 链路；
- 查询主流程：``lightrag/lightrag.py`` 的 ``aquery`` / ``query_data``；
- local 检索路径：``lightrag/operate.py`` 中 low-level 关键词 → 实体 → 一跳邻居。

本案例离线确定性运行：无随机、无时间、集合先排序；语料为 4 篇虚构物流文档之一。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import QueryParam


def main() -> None:
    # 只取第一篇文档搭最小知识库，避免两种查询路径被其他文档干扰。
    doc = S.CORPUS[0]
    engine, stats = S.build_engine(docs=[doc])

    print(S.section("0.4.1 摄取：单篇文档进入 mini 引擎"))
    print(S.kv("doc_id", doc["doc_id"]))
    print(S.kv("doc_text", doc["text"]))
    print(S.kv("ingest_stats", stats.__dict__))
    print(S.stat_line(engine))

    question = "星舟物流的自动分拣线由谁提供"

    print(S.section("0.4.2 naive 查询：仅 chunk 向量召回"))
    naive = engine.query(question, QueryParam(mode="naive", top_k=5))
    print(S.kv("query", question))
    print(S.kv("mode", naive.mode))
    print(S.kv("answer", naive.answer))
    print(S.kv("context_kinds", S.context_kinds(naive)))
    print(S.kv("sources", naive.sources))
    print(S.kv("context_token_estimate", naive.context.token_estimate))
    print(S.kv("cost", naive.cost.__dict__))

    print(S.section("0.4.3 local 查询：low-level 关键词 → 实体 → 一跳邻居"))
    local = engine.query(question, QueryParam(mode="local", top_k=5))
    print(S.kv("query", question))
    print(S.kv("mode", local.mode))
    print(S.kv("answer", local.answer))
    print(S.kv("context_kinds", S.context_kinds(local)))
    print(S.kv("sources", local.sources))
    print(S.kv("context_token_estimate", local.context.token_estimate))
    print(S.kv("cost", local.cost.__dict__))


if __name__ == "__main__":
    main()
