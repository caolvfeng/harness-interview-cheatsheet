#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_19_synthesis_modes.py —— 第 19 章 五种 ResponseSynthesizer 合成模式对照

对应章节：第 19 章（RAG 组成 9 · 五种合成模式）
真实源码：
  - response_synthesizers/simple_summarize.py（SimpleSummarize）
  - response_synthesizers/tree_summarize.py（TreeSummarize）
  - response_synthesizers/refine.py（Refine）
  - response_synthesizers/accumulate.py（Accumulate）
  - response_synthesizers/compact_and_refine.py（CompactAndRefine）
mini 模块：mini_llamaindex/synthesize.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_19_synthesis_modes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ScriptedLLM, fresh_dir, kv, section  # noqa: E402

from llama_index.core.indices.prompt_helper import PromptHelper  # noqa: E402
from llama_index.core.response_synthesizers import get_response_synthesizer  # noqa: E402
from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode  # noqa: E402

import mini_llamaindex as mi  # noqa: E402

CHUNKS = [
    "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。",
    "材料选型：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%。",
    "BOM 成本测算：整车 BOM 中电子电器占比提升到 35%。",
    "供应商报价分析：报价差异常来自良率假设与年降条款。",
]
MODES = ["simple_summarize", "tree_summarize", "refine", "accumulate", "compact"]


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


def real_nodes() -> list[NodeWithScore]:
    return [NodeWithScore(node=TextNode(text=t, metadata={"i": str(i)}), score=None)
            for i, t in enumerate(CHUNKS)]


def mini_nodes() -> list[mi.NodeWithScore]:
    return [mi.NodeWithScore(node=mi.TextNode(text=t, metadata={"i": str(i)}), score=None)
            for i, t in enumerate(CHUNKS)]


def run_one(mode: str, ph_real: PromptHelper, ph_mini: mi.PromptHelper):
    llm_real = ScriptedLLM(lambda p: "ANSWER")
    synth_real = get_response_synthesizer(response_mode=mode, llm=llm_real, prompt_helper=ph_real)
    resp_real = synth_real.synthesize(QueryBundle(query_str="成本构成"), real_nodes())

    llm_mini = mi.ScriptedLLM(lambda p: "ANSWER")
    synth_mini = mi.get_response_synthesizer(response_mode=mode, llm=llm_mini, prompt_helper=ph_mini)
    resp_mini = synth_mini.synthesize(mi.QueryBundle(query_str="成本构成"), mini_nodes())

    kv(f"[{mode}] 真实调用次数 / 回答", f"{len(llm_real.calls)} / {resp_real.response!r}")
    kv(f"[{mode}] mini 调用次数 / 回答", f"{len(llm_mini.calls)} / {resp_mini.response!r}")
    kv(f"[{mode}] 真实 metadata 键", sorted(str(k) for k in resp_real.metadata))
    kv(f"[{mode}] mini metadata", resp_mini.metadata)
    return len(llm_real.calls), len(llm_mini.calls), resp_real.response, resp_mini.response


def main() -> None:
    fresh_dir("demo_19")
    results: list[bool] = []
    ph_real = PromptHelper(context_window=2048, num_output=50)
    ph_mini = mi.PromptHelper(context_window=2048, num_output=50)

    section("1. 五模式合成对照（同一组 4 个节点，ScriptedLLM 固定回 ANSWER）")
    calls: dict[str, tuple[int, int]] = {}
    for mode in MODES:
        section(f"  · {mode}")
        r_calls, m_calls, _r, _m = run_one(mode, ph_real, ph_mini)
        calls[mode] = (r_calls, m_calls)

    results.append(check("simple_summarize 调用次数", calls["simple_summarize"][0], calls["simple_summarize"][1]))
    results.append(check("refine 调用次数", calls["refine"][0], calls["refine"][1]))
    results.append(check("accumulate 调用次数", calls["accumulate"][0], calls["accumulate"][1]))
    results.append(check("compact 调用次数", calls["compact"][0], calls["compact"][1]))

    # ── 2. 空节点合成 ─────────────────────────────────────────────────────────
    section("2. 空节点合成（无检索结果）")
    llm_empty_real = ScriptedLLM(lambda p: "ANSWER")
    synth_empty_real = get_response_synthesizer(response_mode="refine", llm=llm_empty_real)
    empty_real = synth_empty_real.synthesize(QueryBundle(query_str="成本构成"), [])
    kv("真实侧 回答 / source_nodes / 调用次数",
       f"{empty_real.response!r} / {len(empty_real.source_nodes)} / {len(llm_empty_real.calls)}")

    llm_empty_mini = mi.ScriptedLLM(lambda p: "ANSWER")
    synth_empty_mini = mi.get_response_synthesizer(response_mode="refine", llm=llm_empty_mini)
    empty_mini = synth_empty_mini.synthesize(mi.QueryBundle(query_str="成本构成"), [])
    kv("mini 侧 回答 / source_nodes / 调用次数",
       f"{empty_mini.response!r} / {len(empty_mini.source_nodes)} / {len(llm_empty_mini.calls)}")

    results.append(check("空节点回答文案一致", empty_real.response, empty_mini.response))
    results.append(check("空节点 source_nodes 数一致", len(empty_real.source_nodes), len(empty_mini.source_nodes)))
    results.append(check("空节点 LLM 调用次数一致", len(llm_empty_real.calls), len(llm_empty_mini.calls)))

    # ── 3. 对照小结 ───────────────────────────────────────────────────────────
    section("3. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "tree_summarize 调用次数机制不同：真实侧先用 PromptHelper.repack 合并上下文，"
                      "本例 4 节点被打成 1 块因此 1 次调用；mini 按配对树两两合并，4 节点为 3 次调用。")
    kv("已知差异 2", "metadata 口径不同：真实侧 metadata 以节点 id 为键；mini 记 llm_calls，"
                      "compact 另记 packs 箱数。")
    kv("已知差异 3", "accumulate 答案拼接格式不同：真实侧按 `Response N: 答案` 编号分隔；"
                      "mini 用换行直接拼接各段答案。")


if __name__ == "__main__":
    main()
