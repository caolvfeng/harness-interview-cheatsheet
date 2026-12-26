#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_18_synthesizer_prompts.py —— 第 18 章 ResponseSynthesizer 与 PromptHelper

对应章节：第 18 章（RAG 组成 9 · 上下文装配与提示词模板）
真实源码：
  - llama-index-core/llama_index/core/indices/prompt_helper.py（PromptHelper / repack）
  - llama-index-core/llama_index/core/response_synthesizers/factory.py（get_response_synthesizer）
mini 模块：mini_llamaindex/synthesize.py（PromptHelper / get_response_synthesizer）、mini_llamaindex/prompts.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_18_synthesizer_prompts.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ScriptedLLM, fresh_dir, kv, section  # noqa: E402

from llama_index.core.indices.prompt_helper import PromptHelper  # noqa: E402
from llama_index.core.prompts import PromptTemplate  # noqa: E402
from llama_index.core.response_synthesizers import get_response_synthesizer  # noqa: E402
from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode  # noqa: E402

import mini_llamaindex as mi  # noqa: E402

TEMPLATE = (
    "Context information is below.\n"
    "---------------------\n"
    "{context_str}\n"
    "---------------------\n"
    "Given the context information and not prior knowledge, answer the query.\n"
    "Query: {query_str}\n"
    "Answer: "
)
CHUNKS = [
    "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。",
    "材料选型：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%。",
    "BOM 成本测算：整车 BOM 中电子电器占比提升到 35%。",
    "供应商报价分析：报价差异常来自良率假设与年降条款。",
]
PLACEHOLDERS = sorted(set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", TEMPLATE)))


def check(label: str, real_value, mini_value) -> bool:
    same = real_value == mini_value
    kv(f"断言 {label}", f"真实={real_value} mini={mini_value} same={same}")
    return same


def mini_nodes() -> list[mi.NodeWithScore]:
    return [mi.NodeWithScore(node=mi.TextNode(text=t, metadata={"i": str(i)}), score=None)
            for i, t in enumerate(CHUNKS)]


def real_nodes() -> list[NodeWithScore]:
    return [NodeWithScore(node=TextNode(text=t, metadata={"i": str(i)}), score=None)
            for i, t in enumerate(CHUNKS)]


def main() -> None:
    fresh_dir("demo_18")
    results: list[bool] = []

    # ── 1. PromptHelper 契约：窗口、输出预留与可用上下文 ──────────────────────
    section("1. PromptHelper（context_window=2048, num_output=50）")
    ph_real = PromptHelper(context_window=2048, num_output=50)
    ph_mini = mi.PromptHelper(context_window=2048, num_output=50)
    kv("真实侧 context_window / num_output", f"{ph_real.context_window} / {ph_real.num_output}")
    kv("真实侧 chunk_overlap_ratio", ph_real.chunk_overlap_ratio)
    kv("真实侧 是否暴露 max_input_size 属性", hasattr(ph_real, "max_input_size"))
    kv("mini 侧 context_window / num_output", f"{ph_mini.context_window} / {ph_mini.num_output}")
    kv("mini 侧 max_input_size", ph_mini.max_input_size)

    results.append(check("context_window 一致", ph_real.context_window, ph_mini.context_window))
    results.append(check("num_output 预留一致", ph_real.num_output, ph_mini.num_output))

    # ── 2. 文本 QA 模板：占位符与格式化后的完整 prompt ───────────────────────
    section("2. text_qa_template 格式化")
    tpl_real = PromptTemplate(TEMPLATE)
    tpl_mini = mi.PromptTemplate(TEMPLATE)
    context_str = "\n".join(CHUNKS)
    prompt_real = tpl_real.format(query_str="成本构成", context_str=context_str)
    prompt_mini = tpl_mini.format(query_str="成本构成", context_str=context_str)
    kv("模板占位符", PLACEHOLDERS)
    kv("真实侧 完整 prompt 长度", len(prompt_real))
    kv("mini 侧 完整 prompt 长度", len(prompt_mini))
    kv("真实侧 完整 prompt 前 80 字", repr(prompt_real[:80]))
    results.append(check("格式化后完整 prompt 一致", prompt_real, prompt_mini))

    # ── 3. repack 装箱：把节点按可用上下文打成若干箱 ──────────────────────────
    section("3. repack 装箱（4 个短节点）")
    packed_real = ph_real.repack(tpl_real, text_chunks=CHUNKS)
    packed_mini = ph_mini.repack(mini_nodes(), tpl_mini, "成本构成")
    kv("真实侧 装箱数（返回 List[str]）", len(packed_real))
    kv("mini 侧 装箱数（返回 List[List[NodeWithScore]]）", len(packed_mini))
    results.append(check("repack 装箱数一致", len(packed_real), len(packed_mini)))

    # ── 4. compact 合成器：一次装配一箱，调一次 LLM ──────────────────────────
    section("4. compact 合成器（PromptHelper 装箱）")
    llm_real = ScriptedLLM(lambda p: "ANSWER")
    synth_real = get_response_synthesizer(response_mode="compact", llm=llm_real, prompt_helper=ph_real)
    resp_real = synth_real.synthesize(QueryBundle(query_str="成本构成"), real_nodes())
    kv("真实侧 LLM 调用次数", len(llm_real.calls))
    kv("真实侧 回答", repr(resp_real.response))

    llm_mini = mi.ScriptedLLM(lambda p: "ANSWER")
    synth_mini = mi.get_response_synthesizer(response_mode="compact", llm=llm_mini, prompt_helper=ph_mini)
    resp_mini = synth_mini.synthesize(mi.QueryBundle(query_str="成本构成"), mini_nodes())
    kv("mini 侧 LLM 调用次数", len(llm_mini.calls))
    kv("mini 侧 回答", repr(resp_mini.response))

    results.append(check("compact 模式 LLM 调用次数一致", len(llm_real.calls), len(llm_mini.calls)))
    results.append(check("合成回答文本一致", resp_real.response, resp_mini.response))

    # ── 5. 对照小结 ───────────────────────────────────────────────────────────
    section("5. 对照小结")
    kv("一致性断言通过数", f"{sum(results)} / {len(results)}")
    kv("已知差异 1", "真实侧 PromptHelper 没有 max_input_size 属性，可用上下文在切块时临时扣除模板 token；"
                      "mini 直接以 context_window - num_output 作为 max_input_size。")
    kv("已知差异 2", "repack 返回结构不同：真实侧返回重打包后的文本块列表 List[str]；"
                      "mini 返回按箱分组的节点列表 List[List[NodeWithScore]]。")
    kv("探测备注", "实测真实侧 PromptHelper(context_window=200, num_output=50) 在 refine/compact 装箱时会因"
                   "扣除模板 token 后 chunk_size 为负而抛 ValueError，本案例按可用口径取 2048/50。")


if __name__ == "__main__":
    main()
