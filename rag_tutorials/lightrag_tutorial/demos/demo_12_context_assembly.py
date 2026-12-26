# -*- coding: utf-8 -*-
"""第 12 章 上下文组装：图上下文与向量上下文合并、去重、token 预算裁剪。

演示机制（mini_lightrag）
-------------------------
- 对 local 模式原始上下文分别在 ``max_total_tokens = 1200 / 200 / 60`` 三档预算下
  ``assemble_context``：保留条数、``token_estimate``、``dropped`` 随预算收紧的变化；
- 同 ``kind:ref_id`` 重复条目只保留第一条（去重）；
- ``render_context_block`` 把保留条目拼成 prompt 正文块（前 3 行预览）。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 上下文合并与预算裁剪：``lightrag/operate.py``（KG 上下文 + chunk 上下文合并、按总额度
  扣除系统提示 / 查询 / 200 buffer 后分配 chunk 子预算）；
- 预算常量：``lightrag/constants.py``（``DEFAULT_MAX_TOTAL_TOKENS=30000``、
  ``DEFAULT_MAX_ENTITY_TOKENS=6000``、``DEFAULT_MAX_RELATION_TOKENS=8000``）。

口径边界
--------
mini 的 token 为“中文 1 字、其余 4 字符”的教学估算；真实侧用 tiktoken 精确分词，
本案例数字只演示裁剪机制，不可与真实 token 数比较。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, kv, section
from mini_lightrag import (
    QueryParam,
    assemble_context,
    build_local_context,
    extract_keywords,
    render_context_block,
)

QUERY = "星舟物流的冷链专线和调度系统是怎么运转的？"


def main() -> None:
    engine, _ = build_engine()
    param = QueryParam(mode="local", top_k=10)
    keywords = extract_keywords(QUERY, engine.llm)
    raw_contexts = build_local_context(engine, keywords, param)

    print(section("12.1 原始上下文条目（组装前，未去重、未裁剪）"))
    print(kv("raw_entries", len(raw_contexts)))
    print(kv("raw_kinds", sorted({e.kind.value for e in raw_contexts})))
    print(kv("keywords", {"high_level": keywords.high_level, "low_level": keywords.low_level}))

    print(section("12.2 三档 token 预算下的保留与裁剪"))
    for budget in (1200, 200, 60):
        context = assemble_context(raw_contexts, budget)
        print(kv(
            f"max_total_tokens={budget}",
            {
                "kept": len(context.contexts),
                "token_estimate": context.token_estimate,
                "dropped": context.dropped,
                "sources": len(context.sources),
            },
        ))

    print(section("12.3 同 id 重复条目去重"))
    duplicated = raw_contexts + [raw_contexts[0], raw_contexts[2]]
    deduped = assemble_context(duplicated, 1200)
    print(kv("raw_with_duplicates", len(duplicated)))
    print(kv("deduped_kept", len(deduped.contexts)))
    print(kv("unique_keys", len({f"{e.kind.value}:{e.ref_id}" for e in deduped.contexts})))

    print(section("12.4 render_context_block 前 3 行（预算 1200）"))
    block = render_context_block(deduped.contexts)
    for line in block.splitlines()[:3]:
        print(kv("line", line))


if __name__ == "__main__":
    main()
