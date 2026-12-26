# -*- coding: utf-8 -*-
"""第 13 章 重排与引用：来源标注、引用覆盖、证据不足拒答。

演示机制（mini_lightrag）
-------------------------
- ``rerank``：按查询词与文本的词覆盖度重排；同分按 ``id`` 升序；
- ``citation_coverage``：答案中出现的引用标识占给定引用集合的比例（字符串出现口径）；
- 空上下文查询：global 模式 + 语料中不存在的词，返回固定拒答文案并置 ``insufficient=True``。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 重排器：``lightrag/rerank.py``（cross-encoder / LLM 重排；未配置重排模型时静默保持
  检索原序，``applied=False``）；
- 引用表：``lightrag/utils.py``（``reference_list`` 由 chunk 的 ``file_path`` 去重、按
  频次编号，``reference_id`` 从 1 起，``unknown_source`` 不进表）；引用只挂在 chunk 上，
  实体 / 关系不单独生成引用编号；
- 拒答分支：``lightrag/operate.py`` 查询链路上下文为空时的兜底回答。

口径边界
--------
mini 的 ``citation_coverage`` 是字符串出现比例的教学代理，不是真实侧句子级论断绑定；
mini 答案为脚本文案，不含真实 ``[1]`` 式引用编号。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, extract_script, kv, section
from mini_lightrag import (
    LLMRole,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
    citation_coverage,
    rerank,
    score_overlap,
)


def _empty_keywords_engine():
    """关键词 / 查询脚本为空：强制走 fallback 关键词与兜底回答分支。"""
    llm = RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: extract_script()}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
        query=ScriptedLLM({LLMRole.QUERY: [""]}),
        vlm=ScriptedLLM({LLMRole.VLM: []}),
    )
    return build_engine(llm=llm)


def main() -> None:
    print(section("13.1 rerank：覆盖度重排与同分按 id 升序"))
    query = "冷藏车厢 温控"
    hits = [
        {"id": "chk-0003", "text": "云岭生鲜委托星舟物流配送生鲜"},
        {"id": "chk-0001", "text": "自动分拣线每天处理十二万件包裹"},
        {"id": "chk-0002", "text": "华南冷链专线使用冷藏车厢，温控二到八摄氏度"},
        {"id": "chk-0004", "text": "智能调度系统读取冷藏车厢温度数据"},
    ]
    before = [h["id"] for h in hits]
    after = rerank(query, hits)
    print(kv("query", query))
    print(kv("before", before))
    print(kv("after", [{"id": h["id"], "overlap": score_overlap(query, h["text"])} for h in after]))
    tie_hits = [
        {"id": "b-id", "text": "完全无关的文本片段"},
        {"id": "a-id", "text": "另一段无关的文本片段"},
    ]
    print(kv("tie_after", [h["id"] for h in rerank(query, tie_hits)]))
    print(kv("overlap_rule", "去重查询词项在文本中的命中词项数；打分为 0 的条目按 id 升序保留"))

    print(section("13.2 引用覆盖与来源（正常查询）"))
    engine, _ = build_engine()
    result = engine.query("冷链专线的温控与配送合同", QueryParam(mode="mix", top_k=10))
    citations = result.sources
    print(kv("sources", citations))
    print(kv("answer", result.answer))
    print(kv("chunks_hit", result.cost.chunks_hit))
    print(kv("citation_coverage", citation_coverage(result.answer, citations)))
    print(kv("chunk_sources", [s for s in citations if s.startswith("chunk:")]))

    print(section("13.3 证据不足：空上下文拒答（global 模式）"))
    empty_engine, _ = _empty_keywords_engine()
    refused = empty_engine.query("曲速引擎跃迁补偿", QueryParam(mode="global"))
    print(kv("insufficient", refused.insufficient))
    print(kv("answer", refused.answer))
    print(kv("sources", refused.sources))
    print(kv("real_side_note", "真实侧引用按 chunk file_path 去重从 1 编号；实体 / 关系不单独进引用表"))


if __name__ == "__main__":
    main()
