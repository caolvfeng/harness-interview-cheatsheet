# -*- coding: utf-8 -*-
"""第 11 章 五种查询模式：naive / local / global / hybrid / mix 的覆盖与成本对照。

演示机制（mini_lightrag）
-------------------------
同一问题分别按五种模式检索，对照每种模式的上下文来源计数（entity / relation / chunk）、
``sources``、成本记账（prompt_tokens / response_tokens / llm_calls / entities_hit /
relations_hit / chunks_hit）、``token_estimate`` 与 ``dropped``。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 模式字面量与默认值：``lightrag/base.py``（``QueryParam.mode``，默认 ``mix``；字面量含
  ``bypass`` 旁路，mini 未实现该旁路）；
- 检索路径：``lightrag/operate.py``（naive 纯 chunk 向量、local low-level 实体一跳、
  global high-level 关系主题、hybrid 合并、mix 再叠加 chunk）；
- 查询入口：``lightrag/lightrag.py``（``aquery`` / ``query_data``）。

口径边界
--------
mini 的 cost 为教学估算 token；真实侧走 pipeline_metrics 与 tiktoken 精确计数，数值不可直接比较。
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, context_kinds, kv, section
from mini_lightrag import QueryParam

MODES = ["naive", "local", "global", "hybrid", "mix"]
QUERY = "星舟物流的冷链专线和调度系统是怎么运转的？"


def main() -> None:
    engine, stats = build_engine()
    print(section("11.1 导入基线统计"))
    print(kv("stats", stats.__dict__))

    print(section("11.2 五模式检索对照（top_k=10，max_total_tokens=1200）"))
    summary = {}
    for mode in MODES:
        param = QueryParam(mode=mode, top_k=10)
        result = engine.query(QUERY, param)
        kinds = Counter(context_kinds(result))
        cost = result.cost.__dict__
        row = {
            "kinds": dict(sorted(kinds.items())),
            "sources": len(result.sources),
            "token_estimate": result.context.token_estimate,
            "dropped": result.context.dropped,
            "prompt_tokens": cost["prompt_tokens"],
            "response_tokens": cost["response_tokens"],
            "llm_calls": cost["llm_calls"],
            "entities_hit": cost["entities_hit"],
            "relations_hit": cost["relations_hit"],
            "chunks_hit": cost["chunks_hit"],
            "insufficient": result.insufficient,
        }
        summary[mode] = row
        print(kv(mode, row))
        print(kv(f"{mode}.sources", result.sources))

    print(section("11.3 覆盖结论（由本轮实测计数归纳）"))
    for mode in MODES:
        kinds = set(summary[mode]["kinds"])
        print(kv(mode, {"kinds": sorted(kinds), "sources": summary[mode]["sources"]}))
    print(kv(
        "conclusion",
        "naive 仅 chunk；global 仅 relation；local 混合 entity/relation/chunk；"
        "hybrid = local + global；mix = hybrid + naive chunk 召回（受 top_k 与预算裁剪）",
    ))
    print(kv("real_side_note", "真实侧 bypass 为不走检索的旁路模式，mini 五种模式不含 bypass"))


if __name__ == "__main__":
    main()
