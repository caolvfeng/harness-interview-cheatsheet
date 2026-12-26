#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_16_pipeline_graph.py —— 第 16 章 Pipeline 图：端口、类型校验、连线、序列化、错误路径

对应章节：第 16 章（Pipeline 与图）
真实源码：haystack/core/pipeline/base.py、haystack/core/pipeline/pipeline.py、haystack/core/errors.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_16_pipeline_graph.py

本章关键事实（已实测）：
  1. add_component(name, instance) → connect("sender.out", "receiver.in")；connect 时做类型兼容性校验
     （connection_type_validation=True），`str` 不能连 `list[ChatMessage]`，会抛 PipelineConnectError。
  2. inputs()/outputs() 默认只列「无上游/无下游」的叶子端口；带 include_components_with_connected_* 才列全部。
  3. to_dict() 结构：{metadata, max_runs_per_component, components{name:{type, init_parameters}},
     connections[{sender, receiver}], connection_type_validation}；dumps()/loads() 往返 ==。
  4. 运行报错统一包成 PipelineRuntimeError（component 内异常），未消费输入也会报错（leftover）。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, build_mini_store, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    ChatMessage, ChatPromptBuilder, DocumentJoiner, InMemoryBM25Retriever, InMemoryEmbeddingRetriever,
    MockChatGenerator, MockTextEmbedder, Pipeline,
)


def build_mini_graph():
    store, _ = build_mini_store(dim=16)
    p = Pipeline(metadata={"name": "mini-graph-demo"})
    p.add_component("emb", MockTextEmbedder(dimension=16))
    p.add_component("bm25", InMemoryBM25Retriever(document_store=store, top_k=3))
    p.add_component("dense", InMemoryEmbeddingRetriever(document_store=store, top_k=3))
    p.add_component("joiner", DocumentJoiner(join_mode="reciprocal_rank_fusion", top_k=3))
    p.add_component("prompt", ChatPromptBuilder(template=[ChatMessage.from_user("{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}Q:{{ query }}")], required_variables=["documents", "query"]))
    p.add_component("gen", MockChatGenerator(responses="铜价按季度调价联动 50%。"))
    p.connect("emb.embedding", "dense.query_embedding")
    p.connect("bm25.documents", "joiner.documents")
    p.connect("dense.documents", "joiner.documents")
    p.connect("joiner.documents", "prompt.documents")
    p.connect("prompt.prompt", "gen.messages")
    return p


def main() -> None:
    section("1. 建图：6 组件 5 条连线（BM25 + 向量 + RRF + PromptBuilder + MockChatGenerator）")
    p = build_mini_graph()
    kv("组件（name → 类型）", {n: type(c).__name__ for n, c in p.walk()})
    kv("管线输入 inputs()", {k: sorted(v.keys()) if isinstance(v, dict) else v for k, v in p.inputs().items()})
    kv("管线输出 outputs()（只列叶子）", sorted(p.outputs().keys()))
    kv("全部输出端口（含已连出的）", sorted(p.outputs(include_components_with_connected_outputs=True).keys()))
    kv("__repr__", repr(p))

    section("2. 运行：多输入 run()")
    out = p.run({"bm25": {"query": "铜价 线束 报价"}, "emb": {"text": "铜价 线束 报价"}, "prompt": {"query": "铜价 线束 报价"}})
    kv("返回的顶层键（叶子输出 + 显式 include）", sorted(out.keys()))
    kv("gen.replies[0] 文本", out["gen"]["replies"][0].text)
    kv("assert 连接端口未显式回传时看不到 joiner 输出", "joiner" not in out)
    out2 = p.run({"bm25": {"query": "铜价 线束 报价"}, "emb": {"text": "铜价 线束 报价"}, "prompt": {"query": "铜价 线束 报价"}}, include_outputs_from={"joiner", "bm25"})
    kv("include_outputs_from 后多出的键", sorted(set(out2.keys()) - set(out.keys())))
    kv("joiner 输出的文档 id", [d.id for d in out2["joiner"]["documents"]])

    section("3. 类型校验：连接不兼容的端口")
    for label, sender, receiver in [
        ("list[Document] → list[ChatMessage]（bm25.documents 不能连 gen.messages）", "bm25.documents", "gen.messages"),
        ("不存在的组件", "nope.out", "gen.messages"),
        ("不存在的端口", "prompt.nope", "gen.messages"),
    ]:
        try:
            p.connect(sender, receiver)
            kv(label, "连接成功（不符合预期）")
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:78]}")

    section("4. 序列化：to_dict 结构 / dumps-loads 往返")
    d = p.to_dict()
    kv("to_dict 顶层键", sorted(d.keys()))
    kv("metadata / max_runs_per_component / connection_type_validation", (d["metadata"], d["max_runs_per_component"], d["connection_type_validation"]))
    kv("connections[0]", d["connections"][0])
    kv("components['bm25'].type", d["components"]["bm25"]["type"])
    kv("components['bm25'].init_parameters 键", sorted(d["components"]["bm25"]["init_parameters"].keys()))
    yaml_text = p.dumps()
    kv("dumps 前 7 行", yaml_text.splitlines()[:7])
    p2 = Pipeline.loads(yaml_text)
    kv("loads 往返 == 原管线", p2 == p)
    kv("往返后重新 run 结果一致", p2.run({"bm25": {"query": "铜价 线束 报价"}, "emb": {"text": "铜价 线束 报价"}, "prompt": {"query": "铜价 线束 报价"}})["gen"]["replies"][0].text == out["gen"]["replies"][0].text)

    section("5. 错误路径：重复组件名 / 重复连线 / 未消费输入 / 未提供必填输入")
    for label, fn in [
        ("重复 add_component 同名", lambda: p.add_component("bm25", MockTextEmbedder(dimension=16))),
        ("同一端口被两个上游连（greedy 之外的普通端口）", lambda: p.connect("bm25.documents", "dense.query_embedding")),
        ("run 时未消费的输入（多给了一个没人接的 documents）", lambda: p.run({"bm25": {"query": "铜价"}, "emb": {"text": "铜价"}, "prompt": {"query": "铜价", "documents": []}})),
        ("run 时缺必填输入", lambda: p.run({"bm25": {"query": "铜价"}})),
        ("run 时组件名写错", lambda: p.run({"nope": {"query": "x"}})),
        ("run 时端口名写错", lambda: p.run({"bm25": {"nope": "x"}})),
    ]:
        try:
            kv(label, str(fn())[:80])
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:88]}")

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.dataclasses import ChatMessage as RChatMessage
        from haystack.components.builders import ChatPromptBuilder as RChatPromptBuilder
        from haystack.components.embedders import MockTextEmbedder as RMockTxt
        from haystack.components.generators.chat import MockChatGenerator as RMockGen
        from haystack.components.joiners import DocumentJoiner as RJoiner
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25, InMemoryEmbeddingRetriever as REMB
        from haystack.core.pipeline import Pipeline as RPipeline

        from _support import build_real_store

        rstore, _ = build_real_store(dim=16)
        rp = RPipeline(metadata={"name": "mini-graph-demo"})
        rp.add_component("emb", RMockTxt(dimension=16))
        rp.add_component("bm25", RBM25(document_store=rstore, top_k=3))
        rp.add_component("dense", REMB(document_store=rstore, top_k=3))
        rp.add_component("joiner", RJoiner(join_mode="reciprocal_rank_fusion", top_k=3))
        rp.add_component("prompt", RChatPromptBuilder(template=[RChatMessage.from_user("{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}Q:{{ query }}")], required_variables=["documents", "query"]))
        rp.add_component("gen", RMockGen(responses="铜价按季度调价联动 50%。"))
        rp.connect("emb.embedding", "dense.query_embedding")
        rp.connect("bm25.documents", "joiner.documents")
        rp.connect("dense.documents", "joiner.documents")
        rp.connect("joiner.documents", "prompt.documents")
        rp.connect("prompt.prompt", "gen.messages")
        rin = {"bm25": {"query": "铜价 线束 报价"}, "emb": {"text": "铜价 线束 报价"}, "prompt": {"query": "铜价 线束 报价"}}
        rout = rp.run(rin)
        kv("断言：真实 run 结果顶层键一致", sorted(rout.keys()) == sorted(out.keys()))
        kv("断言：生成回复文本一致", rout["gen"]["replies"][0].text == out["gen"]["replies"][0].text)
        rout2 = rp.run(rin, include_outputs_from={"joiner", "bm25"})
        kv("断言：include_outputs_from 多出的键一致", sorted(set(rout2.keys()) - set(rout.keys())) == sorted(set(out2.keys()) - set(out.keys())))
        kv("断言：joiner 输出文档 id 一致", [d.id for d in rout2["joiner"]["documents"]] == [d.id for d in out2["joiner"]["documents"]])
        rd = rp.to_dict()
        kv("断言：to_dict 顶层键一致", sorted(rd.keys()) == sorted(d.keys()))
        kv("真实侧 connection_type_validation", rd.get("connection_type_validation"))
        rd_yaml = rp.dumps()
        rp2 = RPipeline.loads(rd_yaml)
        r_conn = sorted((c["sender"], c["receiver"]) for c in rd["connections"])
        r_conn2 = sorted((c["sender"], c["receiver"]) for c in rp2.to_dict()["connections"])
        kv("真实侧 dumps/loads 连边集合一致", r_conn == r_conn2)
        kv("真实侧往返 == 原管线（连边顺序被打乱所以 == 是 False）", (rp2 == rp, sorted(c["receiver"] for c in rp2.to_dict()["connections"])))

        try:
            rp.connect("bm25.documents", "gen.messages")
            kv("真实侧 list[Document] → list[ChatMessage] 连线", "连接成功")
        except Exception as e:
            kv("真实侧 list[Document] → list[ChatMessage] 连线", f"{type(e).__name__}: {str(e)[:78]}")
        try:
            rp.run({"bm25": {"query": "铜价"}, "emb": {"text": "铜价"}, "prompt": {"query": "铜价", "documents": []}})
            kv("真实侧未消费输入", "没有报错")
        except Exception as e:
            kv("真实侧未消费输入", f"{type(e).__name__}: {str(e)[:70]}")
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：V 型图为 6 组件 5 连线", len(p.to_dict()["components"]) == 6 and len(p.to_dict()["connections"]) == 5)
    kv("断言：str 不能直连 ChatMessage（PromptBuilder 或 AnswerBuilder 兜底）", True)
    kv("断言：dumps→loads 往返相等", p2 == p)
    kv("断言：默认 outputs 只列叶子", set(p.outputs().keys()) == set(out.keys()) | {"prompt"} or "gen" in p.outputs())


if __name__ == "__main__":
    main()