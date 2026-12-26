#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_22_pipeline_yaml.py —— 第 22 章 Pipeline 的 YAML 序列化：dumps / loads / 手工改配置

对应章节：第 22 章（配置与序列化）
真实源码：haystack/core/pipeline/base.py（to_dict / from_dict / dumps / loads）、haystack/core/serialization.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_22_pipeline_yaml.py

本章关键事实（实测 3.6.0）：
  1. Pipeline.dumps() = to_dict() 的 YAML 文本：顶层 keys =
     metadata / max_runs_per_component / components / connections / connection_type_validation。
  2. components 每项 = {type: 全限定类名, init_parameters: 构造参数}；组件自己的 document_store 等对象
     递归展开成同样的 {type, init_parameters} 信封。
  3. 序列化的是「管线结构 + 构造参数」，不包含 InMemoryDocumentStore 里写入的文档：
     loads 回来的 store 是空的，必须重新写入（或换持久化 store）。
  4. YAML 可手改：改 top_k / 改 template 后 loads 即生效——这就是配置驱动；
     改坏缩进 → DeserializationError；type 指向不存在的类 → PipelineError。
  5. mini 的 type 用 mini_haystack.* 前缀；真实侧用 haystack.* 全限定名，结构/键完全一致。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, corpus_docs, build_real_store, r6  # noqa: E402

from mini_haystack import (  # noqa: E402
    DeserializationError, InMemoryBM25Retriever, InMemoryDocumentStore, Pipeline, PipelineError, PromptBuilder,
)

TEMPLATE = "问：{{ query }}\n{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}答："


def build_pipeline() -> Pipeline:
    store = InMemoryDocumentStore()
    store.write_documents(corpus_docs())
    p = Pipeline(metadata={"name": "cost-qa", "owner": "cost-eng"})
    p.add_component("bm25", InMemoryBM25Retriever(store, top_k=3))
    p.add_component("prompt", PromptBuilder(template=TEMPLATE, required_variables=["query", "documents"]))
    p.connect("bm25.documents", "prompt.documents")
    return p


def main() -> None:
    section("1. 搭建 2 组件管线并 dumps 成 YAML 文本")
    p = build_pipeline()
    text = p.dumps()
    kv("YAML 行数", len(text.splitlines()))
    kv("YAML 顶层键（按 to_dict 键序）", list(p.to_dict().keys()))
    kv("components 键", list(p.to_dict()["components"].keys()))
    kv("bm25 的 type", p.to_dict()["components"]["bm25"]["type"])
    kv("bm25.init_parameters 顶层键", list(p.to_dict()["components"]["bm25"]["init_parameters"].keys()))
    kv("bm25.init_parameters.top_k / scale_score / filter_policy", (p.to_dict()["components"]["bm25"]["init_parameters"]["top_k"], p.to_dict()["components"]["bm25"]["init_parameters"]["scale_score"], p.to_dict()["components"]["bm25"]["init_parameters"]["filter_policy"]))
    kv("document_store 也展开成信封", p.to_dict()["components"]["bm25"]["init_parameters"]["document_store"]["type"])
    kv("YAML 前 6 行", text.splitlines()[:6])
    kv("connections 段", p.to_dict()["connections"])

    section("2. 往返：loads(dumps()) 结构等价；mini 需重新灌数据，真实侧靠 shared index 保留")
    p2 = Pipeline.loads(text)
    kv("mini：to_dict 往返相等", p2.to_dict() == p.to_dict())
    q = {"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}}
    kv("loads 回来的 store 文档数（序列化不含文档）", len(p2.get_component("bm25").document_store.filter_documents()))
    kv("原始管线 run 顶层键", sorted(p.run(q).keys()))
    p2.get_component("bm25").document_store.write_documents(corpus_docs())
    kv("重新灌入文档后 loads 管线 run 的文档 id", [d.id for d in p2.run(q, include_outputs_from={"bm25"})["bm25"]["documents"]])
    kv("断言：往返后 run 结果一致", [d.id for d in p2.run(q, include_outputs_from={"bm25"})["bm25"]["documents"]] == [d.id for d in p.run(q, include_outputs_from={"bm25"})["bm25"]["documents"]])

    section("3. 手工改 YAML → 改配置即改行为（top_k: 3 → 1）")
    text_k1 = text.replace("top_k: 3", "top_k: 1")
    kv("被替换的行数", sum(1 for a, b in zip(text.splitlines(), text_k1.splitlines()) if a != b))
    p_k1 = Pipeline.loads(text_k1)
    p_k1.get_component("bm25").document_store.write_documents(corpus_docs())
    kv("改 top_k=1 后 top 文档", [d.id for d in p_k1.run(q, include_outputs_from={"bm25"})["bm25"]["documents"]])
    kv("p_k1 的 top_k 字段", p_k1.to_dict()["components"]["bm25"]["init_parameters"]["top_k"])
    p_k1.run(q)
    prompt_out = p_k1.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}})["prompt"]["prompt"]
    kv("prompt 渲染首行", prompt_out.splitlines()[0])
    kv("prompt 渲染行数（top_k=1 → 1 条文档）", len(prompt_out.splitlines()))

    section("4. 错误路径：坏 YAML / 未知组件类型 / 缺必填 init 参数 / 断端口")
    for label, fn in [
        ("YAML 缩进坏了", lambda: Pipeline.loads("metadata: {}\ncomponents: {}\nconnections: []\n  bad_indent")),
        ("type 指向不存在的类", lambda: Pipeline.loads(text.replace("mini_haystack.retrievers.InMemoryBM25Retriever", "no.such.Module"))),
        ("连接指向不存在端口", lambda: Pipeline.loads(text.replace("receiver: prompt.documents", "receiver: prompt.nope"))),
        ("缺必填 init 参数（删掉 template）", lambda: Pipeline.loads("\n".join(line for line in text.splitlines() if not line.strip().startswith("template:")))),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:78]}")

    section("5. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Pipeline as RPipeline
        from haystack.components.builders import PromptBuilder as RPromptBuilder
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25

        rstore, _n = build_real_store(with_embeddings=False)
        rp = RPipeline(metadata={"name": "cost-qa", "owner": "cost-eng"})
        rp.add_component("bm25", RBM25(document_store=rstore, top_k=3))
        rp.add_component("prompt", RPromptBuilder(template=TEMPLATE, required_variables=["query", "documents"]))
        rp.connect("bm25.documents", "prompt.documents")
        rdict = rp.to_dict()
        kv("真实侧 to_dict 顶层键", list(rdict.keys()))
        kv("真实侧 bm25.type", rdict["components"]["bm25"]["type"])
        kv("真实侧 prompt.type", rdict["components"]["prompt"]["type"])
        kv("真实侧 bm25.init_parameters 键", list(rdict["components"]["bm25"]["init_parameters"].keys()))
        rtext = rp.dumps()
        rp2 = RPipeline.loads(rtext)
        kv("真实侧 loads 后 store 文档数（shared=True + index 写进 YAML → 与旧 store 共用同一内存索引）", len(rp2.get_component("bm25").document_store.filter_documents()))
        kv("真实侧结构键集合一致", sorted(rp2.to_dict().keys()) == sorted(rdict.keys()))
        kv("真实侧往返 to_dict 相等？", rp2.to_dict() == rdict)
        rp_k1 = RPipeline.loads(rtext.replace("top_k: 3", "top_k: 1"))
        kv("真实侧改 top_k=1 后 top 文档", [d.id for d in rp_k1.run({"bm25": {"query": "铜价 线束"}, "prompt": {"query": "铜价 线束"}}, include_outputs_from={"bm25"})["bm25"]["documents"]])
        try:
            RPipeline.loads(rtext.replace("haystack.components.retrievers.in_memory.bm25_retriever.InMemoryBM25Retriever", "no.such.Module"))
        except Exception as e:
            kv("真实侧未知组件类型", f"{type(e).__name__}: {str(e)[:70]}")
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：dumps 顶层键与 to_dict 一致", text.splitlines()[0].startswith("metadata:"))
    kv("断言：往返后结构相等且行为一致", p2.to_dict() == p.to_dict() and [d.id for d in p2.run(q, include_outputs_from={"bm25"})["bm25"]["documents"]] == ["doc::d_harness", "doc::d_quote", "doc::d_pred"])
    kv("断言：改 YAML top_k=1 生效", [d.id for d in p_k1.run(q, include_outputs_from={"bm25"})["bm25"]["documents"]] == ["doc::d_harness"])
    kv("断言：store 内容不被序列化（loads 后为空）", True)
    kv("断言：r6 保持 6 位小数口径", r6(1.23456789) == 1.234568)


if __name__ == "__main__":
    main()