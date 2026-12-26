#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_28_observability_eval.py —— 第 28 章 可观测、评测与限流

对应章节：第 28 章（RAG 组成 12 · 可观测 / 评测 / 限流）
真实源码：llama_index/core/instrumentation/（get_dispatcher / BaseEventHandler，实体在
          llama-index-instrumentation）；evaluation/faithfulness.py、relevancy.py、
          retrieval/evaluator.py；rate_limiter.py（TokenBucketRateLimiter）
mini 模块：mini_llamaindex/observability.py、evaluation.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_28_observability_eval.py
"""
from __future__ import annotations

import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import DeterministicEmbedding, ScriptedLLM, COST_CORPUS, section, kv  # noqa: E402

from llama_index.core import Settings, VectorStoreIndex  # noqa: E402
from llama_index.core.schema import Document  # noqa: E402
from llama_index.core.instrumentation import get_dispatcher  # noqa: E402
from llama_index.core.instrumentation.event_handlers.base import BaseEventHandler  # noqa: E402
from llama_index.core.evaluation import FaithfulnessEvaluator, RelevancyEvaluator  # noqa: E402
from llama_index.core.evaluation.retrieval.evaluator import RetrieverEvaluator  # noqa: E402
from llama_index.core.chat_engine import ContextChatEngine  # noqa: E402
from llama_index.core.memory import ChatMemoryBuffer  # noqa: E402
import llama_index.core.rate_limiter as rl  # noqa: E402
from pydantic import PrivateAttr  # noqa: E402

import mini_llamaindex as m  # noqa: E402

SUBSET = ["d_harness", "d_alum"]


def real_category(name: str) -> str:
    if name.startswith("Embedding"):
        return "embedding"
    if name.startswith("Retrieval"):
        return "retrieval"
    if name.startswith("Synthesize"):
        return "synthesis"
    if name.startswith("LLM"):
        return "llm"
    if name.startswith(("Query", "GetResponse")):
        return "query"
    return "other"


class RealCapture(BaseEventHandler):
    _events: list = PrivateAttr(default_factory=list)

    def handle(self, event, **kwargs):
        self._events.append(type(event).__name__)


def main() -> None:
    section("1. 真实侧：挂自定义 EventHandler 统计一次 query 的事件")
    Settings.embed_model = DeterministicEmbedding(16)
    Settings.llm = ScriptedLLM(lambda _p: "脚本化离线回答：线束单价 12.5 元")
    docs = [Document(doc_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
            for x in COST_CORPUS if x["id"] in SUBSET]
    index = VectorStoreIndex.from_documents(docs)
    qe = index.as_query_engine(similarity_top_k=2)
    ret = index.as_retriever(similarity_top_k=2)

    disp = get_dispatcher()
    capture = RealCapture()
    disp.add_event_handler(capture)
    resp = qe.query("线束单价多少")
    # 再走一轮对话引擎，让 llm.chat 类事件也进入捕获
    r_ce = ContextChatEngine(retriever=ret, llm=Settings.llm,
                             memory=ChatMemoryBuffer.from_defaults(), prefix_messages=[])
    r_ce.chat("线束单价")
    r_counter = collections.Counter(real_category(n) for n in capture._events)
    kv("事件总数", len(capture._events))
    kv("分类计数", dict(sorted(r_counter.items())))

    section("2. 真实侧：忠实度 / 相关性评测（脚本回 YES）")
    fe = FaithfulnessEvaluator(ScriptedLLM(lambda _p: "YES"))
    fr = fe.evaluate_response(query="线束", response=resp)
    kv("Faithfulness passing", fr.passing)
    kv("Faithfulness score", fr.score)
    kv("Faithfulness feedback", repr(fr.feedback))
    rv = RelevancyEvaluator(ScriptedLLM(lambda _p: "YES"))
    rr = rv.evaluate_response(query="线束", response=resp)
    kv("Relevancy passing", rr.passing)
    kv("Relevancy score", rr.score)

    section("3. 真实侧：检索评测 hit_rate / mrr（1 命中 1 未命中）")
    reval = RetrieverEvaluator.from_metric_names(["hit_rate", "mrr"], retriever=ret)
    hit_id = ret.retrieve("线束")[0].node.node_id
    er1 = reval.evaluate("线束", [hit_id]).metric_vals_dict
    er2 = reval.evaluate("不存在主题", ["nope"]).metric_vals_dict
    kv("命中查询指标", er1)
    kv("未命中查询指标", er2)
    kv("真实侧有 evaluate_queries", hasattr(reval, "evaluate_queries"))

    section("4. 真实侧：限流能力探测（不阻塞等待）")
    kv("TokenBucketRateLimiter 存在", hasattr(rl, "TokenBucketRateLimiter"))
    kv("acquire 可用", hasattr(rl.TokenBucketRateLimiter, "acquire"))
    kv("async_acquire 可用", hasattr(rl.TokenBucketRateLimiter, "async_acquire"))

    section("5. mini 侧：InMemorySpanHandler 收集 span")
    m.Settings.embed_model = m.MockEmbedding(16)
    m.Settings.llm = m.ScriptedLLM(lambda _p: "脚本化离线回答：线束单价 12.5 元")
    mdocs = [m.Document(node_id=x["id"], text=x["text"], metadata={"cat": x["cat"]})
             for x in COST_CORPUS if x["id"] in SUBSET]
    midx = m.VectorStoreIndex.from_documents(mdocs)
    m.reset_dispatcher()
    handler = m.InMemorySpanHandler()
    m.get_dispatcher().add_event_handler(handler)
    mqe = midx.as_query_engine(similarity_top_k=2)
    mresp = mqe.query("线束单价多少")
    mret = midx.as_retriever(similarity_top_k=2)
    mce = m.ContextChatEngine(retriever=mret, llm=m.Settings.llm)
    mce.chat("线束单价")
    m_spans = [(s.event_type, s.name) for s in handler.spans]
    kv("span 列表", m_spans)
    m_types = {t for t, _ in m_spans}
    kv("覆盖 retrieval", "retrieval" in m_types)
    kv("覆盖 llm.complete", "llm.complete" in m_types)
    kv("覆盖 llm.chat", "llm.chat" in m_types)
    kv("覆盖 synthesis", "synthesis" in m_types)

    mfe = m.FaithfulnessEvaluator(m.ScriptedLLM(lambda _p: "YES"))
    mfr = mfe.evaluate_response(query="线束", response=mresp)
    kv("mini Faithfulness", (mfr["passing"], mfr["score"]))
    mrv = m.RelevancyEvaluator(m.ScriptedLLM(lambda _p: "YES"))
    mrr = mrv.evaluate_response(query="线束", response=mresp)
    kv("mini Relevancy", (mrr["passing"], mrr["score"]))

    mhit = mret.retrieve("线束")[0].node.node_id
    mreval = m.RetrieverEvaluator(mret)
    mres = mreval.evaluate_queries([
        {"query": "线束", "expected_ids": [mhit]},
        {"query": "不存在主题", "expected_ids": ["nope"]},
    ])
    kv("mini 检索指标", mres["metrics"])
    kv("mini 有 evaluate_queries", hasattr(mreval, "evaluate_queries"))
    kv("mini TokenBucketRateLimiter 存在", hasattr(m, "TokenBucketRateLimiter"))

    section("6. 对照小结")
    mini_llm_ok = any(t.startswith("llm") for t in m_types)
    kv("一致性 两侧都有 retrieval/llm/synthesis span",
       {"retrieval", "llm", "synthesis"} <= set(r_counter)
       and {"retrieval", "synthesis"} <= m_types and mini_llm_ok)
    kv("一致性 评测 passing=True score=1.0",
       (fr.passing, fr.score) == (mfr["passing"], mfr["score"]) == (True, 1.0))
    kv("一致性 检索指标 0.5/0.5", er1["hit_rate"] >= 1.0 and er2["hit_rate"] == 0.0
       and mres["metrics"]["hit_rate"] == 0.5 and mres["metrics"]["mrr"] == 0.5)
    kv("已知差异", "真实事件是类名事件（Embedding/Retrieval/Synthesize/LLM/Query *StartEvent/*EndEvent），"
                 "mini 是字符串 tag（retrieval/llm.complete/llm.chat/synthesis）；"
                 "真实 RetrieverEvaluator 只按 node_id 匹配，mini 同时匹配 node_id 与 ref_doc_id；"
                 "真实侧无 evaluate_queries 批量方法（逐条 evaluate），mini 提供 evaluate_queries 聚合；"
                 "真实侧有 TokenBucketRateLimiter，mini 未收录限流组件")


if __name__ == "__main__":
    main()
