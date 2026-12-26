# -*- coding: utf-8 -*-
"""第 15 章 多轮与改写：会话历史进入查询，mini 无独立查询改写步骤。

演示机制（mini_lightrag）
-------------------------
- 对比「原问题」与「历史问句 + 追问拼接后的问题」在 ``extract_keywords`` 规则兜底
  （fallback）下的关键词结果，以及 naive / local 检索命中的差异；
- 演示 ``fallback_keywords`` 的确定性输出（同输入两次结果一致）。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 历史字段：``lightrag/base.py``（``conversation_history``，格式 ``[{"role","content"}]``）；
- 历史透传：``lightrag/operate.py``（``history_messages`` 只带入 LLM 上下文，不参与检索）；
- 缓存旁路：``lightrag/operate.py``（带历史记录的请求答案缓存完全旁路，既不读也不写）；
- 仓库内不存在 condense / rewrite / standalone 等独立查询改写步骤。

口径边界
--------
mini 的“拼接历史”只是把历史问句并入检索字符串；代词解析 / 独立问题化是真实侧也未实现的
环节，本案例不模拟 LLM 改写。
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
    build_local_context,
    build_naive_context,
    extract_keywords,
    fallback_keywords,
)

ORIGINAL = "星舟物流开通了什么线路？"
FOLLOWUP = "它的温控范围是多少？"
COMBINED = f"{ORIGINAL}{FOLLOWUP}"


def _fallback_engine():
    llm = RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: extract_script()}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
        query=ScriptedLLM({LLMRole.QUERY: [""]}),
        vlm=ScriptedLLM({LLMRole.VLM: []}),
    )
    return build_engine(llm=llm)


def _probe(engine, query: str):
    keywords = extract_keywords(query, engine.llm)
    naive = build_naive_context(engine, query, QueryParam(mode="naive", top_k=10))
    local = build_local_context(engine, keywords, QueryParam(mode="local", top_k=10))
    return {
        "fallback_high": keywords.high_level,
        "fallback_low": keywords.low_level,
        "source": keywords.source,
        "naive_hits": [e.ref_id for e in naive],
        "local_kinds": sorted({e.kind.value for e in local}),
        "local_hits": [e.ref_id for e in local],
    }


def main() -> None:
    engine, _ = _fallback_engine()

    print(section("15.1 规则兜底关键词：原问题 vs 拼接历史后的问题"))
    a = _probe(engine, ORIGINAL)
    b = _probe(engine, COMBINED)
    print(kv("original", ORIGINAL))
    print(kv("combined", COMBINED))
    print(kv("original_keywords", {"high": a["fallback_high"], "low": a["fallback_low"], "source": a["source"]}))
    print(kv("combined_keywords", {"high": b["fallback_high"], "low": b["fallback_low"], "source": b["source"]}))

    print(section("15.2 检索命中差异（fallback 路径）"))
    print(kv("original_naive", a["naive_hits"]))
    print(kv("combined_naive", b["naive_hits"]))
    print(kv("original_local", {"kinds": a["local_kinds"], "hits": a["local_hits"]}))
    print(kv("combined_local", {"kinds": b["local_kinds"], "hits": b["local_hits"]}))

    print(section("15.3 fallback_keywords 确定性"))
    once = fallback_keywords(COMBINED)
    twice = fallback_keywords(COMBINED)
    print(kv("reproducible", once.high_level == twice.high_level and once.low_level == twice.low_level))

    print(section("15.4 真实侧口径（只读锚点，未运行真实模型）"))
    print(kv("history_in_retrieval", False))
    print(kv("history_goes_to_llm_context", True))
    print(kv("answer_cache_bypass_with_history", True))
    print(kv("rewrite_step", "真实侧无 condense / rewrite / standalone 独立改写步骤；mini 同样不做改写"))


if __name__ == "__main__":
    main()
