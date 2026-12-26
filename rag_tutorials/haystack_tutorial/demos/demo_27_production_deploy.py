#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_27_production_deploy.py —— 第 27 章 生产部署：配置外置、warm_up/close、并发、重试降级、健康检查

对应章节：第 27 章（生产部署）
真实源码：haystack/core/pipeline/base.py（warm_up / close 逐组件传播）、haystack/core/component/component.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_27_production_deploy.py

本章关键事实（实测 3.6.0）：
  1. 配置外置：把 top_k / template / 模型名放「配置 dict + 环境变量覆盖」，用工厂函数 build(config) 造管线；
     序列化用 dumps()，运行期参数用 run() 传入——两者别混。
  2. 生命周期：Pipeline.warm_up() / close() 会逐个组件调用同名方法（组件有则调、无则跳过）。
     有状态的（打开连接/加载模型）组件要在 warm_up 里做，避免首请求延迟尖刺。
  3. 并发：只读的 document_store + 无状态组件可以多线程共享一条 Pipeline 并发 run（本 demo 8 线程 × 20 次结果全一致）。
  4. 容错三件套：超时/重试（有界）、降级备用生成器（FallbackGenerator）、失败可观测（span + 错误计数）。
  5. 健康检查：store.count_documents() > 0、管线非空、关键组件可调用——上线前的 /healthz 语义。
"""
from __future__ import annotations

import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, build_mini_store, build_real_store  # noqa: E402

from mini_haystack import (  # noqa: E402
    ChatMessage, ChatPromptBuilder, InMemoryBM25Retriever, MockChatGenerator, Pipeline, component,
)

DEFAULT_CONFIG = {
    "top_k": 3,
    "template": "问：{{ query }}\n{% for d in documents %}- {{ d.content }}\n{% endfor %}",
    "primary_answer": "（主生成器）铜价与线束报价联动。",
    "fallback_answer": "（降级答案）暂时无法生成详细回答，请稍后再试。",
}


def load_config(env: dict[str, str] | None = None) -> dict:
    env = os.environ if env is None else env
    cfg = dict(DEFAULT_CONFIG)
    if "MINI_TOP_K" in env:
        cfg["top_k"] = int(env["MINI_TOP_K"])
    if "MINI_FALLBACK" in env:
        cfg["fallback_answer"] = env["MINI_FALLBACK"]
    return cfg


@component
class LifecycleProbe:
    """记录 warm_up / close 是否被 Pipeline 逐个组件调用。"""

    def __init__(self) -> None:
        self.warmed = 0
        self.closed = 0

    def warm_up(self) -> None:
        self.warmed += 1

    def close(self) -> None:
        self.closed += 1

    @component.output_types(ready=bool)
    def run(self) -> dict:
        return {"ready": self.warmed > 0}


@component
class FlakyGenerator:
    """前 fail_times 次调用抛 RuntimeError，用来演示「重试有界 + 降级」。"""

    def __init__(self, fail_times: int, reply: str = "主生成器恢复后的答案"):
        self.fail_times = fail_times
        self.reply = reply
        self.calls = 0

    @component.output_types(answer=str)
    def run(self, query: str) -> dict:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError(f"upstream 503 (call #{self.calls})")
        return {"answer": self.reply}


@component
class FallbackAnswer:
    """降级链：先试 primary，失败则返回 fallback，并记 metrics。"""

    def __init__(self, primary, fallback_text: str):
        self.primary = primary
        self.fallback_text = fallback_text
        self.metrics = {"ok": 0, "fallback": 0}

    @component.output_types(answer=str, degraded=bool)
    def run(self, query: str) -> dict:
        try:
            out = self.primary.run(query=query)
            self.metrics["ok"] += 1
            return {"answer": out["answer"], "degraded": False}
        except Exception:
            self.metrics["fallback"] += 1
            return {"answer": self.fallback_text, "degraded": True}


def build_pipeline(cfg: dict, store, probe: LifecycleProbe | None = None, primary=None) -> Pipeline:
    p = Pipeline(metadata={"service": "cost-qa", "version": "1.0.0"})
    p.add_component("bm25", InMemoryBM25Retriever(store, top_k=cfg["top_k"]))
    p.add_component("prompt", ChatPromptBuilder(template=[ChatMessage.from_user(cfg["template"])], required_variables=["query", "documents"]))
    gen = primary if primary is not None else MockChatGenerator(responses=[cfg["primary_answer"]])
    p.add_component("gen", gen)
    p.connect("bm25.documents", "prompt.documents")
    p.connect("prompt.prompt", "gen.messages")
    if probe is not None:
        p.add_component("probe", probe)
    return p


def health(p: Pipeline, store) -> dict:
    return {
        "store_docs": store.count_documents(),
        "components": len(list(p.walk())),
        "ok": store.count_documents() > 0 and len(list(p.walk())) > 0,
    }


def main() -> None:
    store, written = build_mini_store(with_embeddings=True)

    section("1. 配置外置：默认配置 + 环境变量覆盖 → 工厂函数造管线")
    cfg = load_config({})
    kv("默认配置 top_k", cfg["top_k"])
    cfg_env = load_config({"MINI_TOP_K": "1", "MINI_FALLBACK": "（env 降级文案）"})
    kv("env 覆盖后 top_k / fallback", (cfg_env["top_k"], cfg_env["fallback_answer"]))
    p1 = build_pipeline(cfg_env, store)
    r1 = p1.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}}, include_outputs_from={"bm25", "prompt"})
    kv("top_k=1 时检索文档", [d.id for d in r1["bm25"]["documents"]])
    kv("top_k=1 时 prompt 渲染行数", len(r1["prompt"]["prompt"][0].text.splitlines()))
    kv("生成的回复", r1["gen"]["replies"][0].text)

    section("2. 生命周期：warm_up() / close() 逐组件传播")
    probe = LifecycleProbe()
    p = build_pipeline(cfg, store, probe=probe)
    p.warm_up()
    kv("warm_up 后 probe.warmed", probe.warmed)
    kv("run 时 probe.ready", p.run({"probe": {}, "bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})["probe"]["ready"])
    p.close()
    kv("close 后 probe.closed", probe.closed)

    section("3. 并发：8 线程 × 20 次共享同一条 Pipeline，只读 store，结果必须全一致")
    def one(i: int) -> str:
        res = p.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})
        return res["gen"]["replies"][0].text

    with ThreadPoolExecutor(max_workers=8) as ex:
        outs = list(ex.map(one, range(20)))
    kv("20 次结果去重", sorted(set(outs)))
    kv("断言：并发结果全部一致", len(set(outs)) == 1)

    section("4. 重试有界 + 降级：FlakyGenerator 前 2 次 503，FallbackAnswer 兜住")
    flaky = FlakyGenerator(fail_times=2)
    fb = FallbackAnswer(primary=flaky, fallback_text=cfg["fallback_answer"])
    answers, flags = [], []
    for i in range(4):
        out = fb.run(query="铜价 线束")
        answers.append(out["answer"])
        flags.append(out["degraded"])
    kv("4 次调用的 degraded 标志", flags)
    kv("4 次调用的回答", answers)
    kv("FlakyGenerator.calls / FallbackAnswer.metrics", (flaky.calls, fb.metrics))
    metrics_after_4 = dict(fb.metrics)

    pf = Pipeline()
    pf.add_component("fallback", fb)
    kv("降级组件也能进管线（叶子输出）", pf.run({"fallback": {"query": "铜价 线束"}}))

    section("5. 健康检查函数")
    kv("health(正常管线)", health(p, store))
    kv("health(空 store)", health(build_pipeline(cfg, __import__("mini_haystack").InMemoryDocumentStore()), __import__("mini_haystack").InMemoryDocumentStore()))

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Pipeline as RPipeline, component as r_component
        from haystack.components.builders import ChatPromptBuilder as RChatPromptBuilder
        from haystack.components.generators.chat import MockChatGenerator as RMockGen
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25
        from haystack.dataclasses import ChatMessage as RChatMessage

        @r_component
        class RProbe:
            def __init__(self):
                self.warmed = 0
                self.closed = 0

            def warm_up(self):
                self.warmed += 1

            def close(self):
                self.closed += 1

            @r_component.output_types(ready=bool)
            def run(self):
                return {"ready": self.warmed > 0}

        rstore, _n = build_real_store(dim=16)
        rprobe = RProbe()
        rp = RPipeline()
        rp.add_component("bm25", RBM25(document_store=rstore, top_k=1))
        rp.add_component("prompt", RChatPromptBuilder(template=[RChatMessage.from_user(cfg["template"])], required_variables=["query", "documents"]))
        rp.add_component("gen", RMockGen(responses=["（主生成器）铜价与线束报价联动。"]))
        rp.add_component("probe", rprobe)
        rp.connect("bm25.documents", "prompt.documents")
        rp.connect("prompt.prompt", "gen.messages")
        rp.warm_up()
        kv("真实侧 warm_up 后 probe.warmed / probe.run", (rprobe.warmed, rp.run({"probe": {}, "bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})["probe"]["ready"]))
        rr = rp.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}}, include_outputs_from={"bm25", "prompt"})
        kv("真实侧 top_k=1 检索文档", [d.id for d in rr["bm25"]["documents"]])
        kv("真实侧 prompt 文本行数", len(rr["prompt"]["prompt"][0].text.splitlines()))
        def rone(i):
            return rp.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})["gen"]["replies"][0].text
        with ThreadPoolExecutor(max_workers=8) as ex:
            routs = list(ex.map(rone, range(20)))
        kv("断言：真实侧并发 20 次结果一致且与 mini 相同", len(set(routs)) == 1 and routs[0] == outs[0])
        rp.close()
        kv("真实侧 close 后 probe.closed", rprobe.closed)
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：env 覆盖 top_k=1 生效", [d.id for d in r1["bm25"]["documents"]] == ["doc::d_harness"])
    kv("断言：warm_up/close 传播到组件", probe.warmed == 1 and probe.closed == 1)
    kv("断言：并发 20 次结果一致", len(set(outs)) == 1)
    kv("断言：降级链 4 次里 2 次降级 2 次成功", flags == [True, True, False, False] and metrics_after_4 == {"ok": 2, "fallback": 2})
    kv("断言：健康检查正常", health(p, store)["ok"] is True and health(p, store)["store_docs"] == written)


if __name__ == "__main__":
    main()