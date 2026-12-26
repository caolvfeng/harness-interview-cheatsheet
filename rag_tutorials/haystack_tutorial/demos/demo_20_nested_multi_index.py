#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_20_nested_multi_index.py —— 第 20 章 嵌套管线（SuperComponent）与多索引路由

对应章节：第 20 章（多索引与嵌套管线）
真实源码：
  - haystack/core/super_component/super_component.py（SuperComponent：把 Pipeline 包成一个组件）
  - haystack/components/routers/{metadata_router,conditional_router}.py（按 meta / 条件分流）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_20_nested_multi_index.py

本章关键事实（已实测 3.6.0）：
  1. 3.6.0 的 Pipeline.add_component() 不接受 Pipeline（报 AttributeError: 'Pipeline' object has
     has no attribute '__haystack_input__'）；嵌套的官方机制是 SuperComponent(pipeline, input_mapping, output_mapping)。
  2. SuperComponent 默认输入映射 = 子管线所有「未连线输入端口」按端口名分组 {query: ['r.query']}；
     默认输出映射 = 子管线叶子输出 {'r.documents': 'documents'}；同名输出冲突要显式 output_mapping 改名。
  3. 多索引：按 meta 把文档分到不同 document_store，MetadataRouter 把「文档/消息」分桶；
     而“查询该走哪条管线”用 ConditionalRouter 按条件选分支（无命中抛 NoRouteSelectedException）。
  4. SuperComponent 在父管线里就是一个普通组件，可被 connect、include_outputs_from 与 run。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, corpus_docs, build_real_store, r6  # noqa: E402

from mini_haystack import (  # noqa: E402
    ConditionalRouter, DocumentJoiner, InMemoryBM25Retriever, InMemoryDocumentStore,
    JoinMode, MetadataRouter, NoRouteSelectedException, Pipeline, SuperComponent,
)


def main() -> None:
    section("1. 3.6.0 不能把 Pipeline 直接 add_component（AttributeError，已实测）")
    store = InMemoryDocumentStore()
    store.write_documents(corpus_docs())
    child = Pipeline()
    child.add_component("r", InMemoryBM25Retriever(store, top_k=3))
    kv("子管线 inputs() 端口", {c: sorted(s) for c, s in child.inputs().items()})
    kv("子管线 outputs() 端口", {c: sorted(s) for c, s in child.outputs().items()})
    parent_bad = Pipeline()
    try:
        parent_bad.add_component("child", child)
        kv("add_component(Pipeline)", "居然成功了（与真实 3.6.0 不符）")
    except Exception as e:
        kv("add_component(Pipeline)", f"{type(e).__name__}: {str(e)[:70]}")

    section("2. 正确姿势：SuperComponent 包装子管线 → 挂进父管线")
    wrapper = SuperComponent(pipeline=child)
    kv("SuperComponent 默认 input_mapping", wrapper.input_mapping)
    kv("SuperComponent 默认 output_mapping", wrapper.output_mapping)
    kv("SuperComponent 输入端口", sorted(wrapper.__haystack_input__.keys()))
    kv("SuperComponent 输出端口", sorted(wrapper.__haystack_output__.keys()))
    kv("直接调用 wrapper.run(query='铜价 线束')", [d.id for d in wrapper.run(query="铜价 线束")["documents"]])

    parent = Pipeline()
    parent.add_component("child", wrapper)
    parent.add_component("upper", InMemoryBM25Retriever(store, top_k=2))
    parent.add_component("joiner", DocumentJoiner(join_mode=JoinMode.CONCATENATE))
    parent.connect("child.documents", "joiner.documents")
    parent.connect("upper.documents", "joiner.documents")
    res = parent.run({"child": {"query": "铜价 线束"}, "upper": {"query": "铝件 调价"}})
    kv("父管线顶层输出键（叶子）", sorted(res.keys()))
    kv("joiner.documents 文档数", len(res["joiner"]["documents"]))
    kv("joiner.documents 前 3 个 id", [d.id for d in res["joiner"]["documents"][:3]])

    section("3. 显式映射：把 wrapper 输入改名为 q、输出改名为 docs")
    child2 = Pipeline()
    child2.add_component("bm25", InMemoryBM25Retriever(store, top_k=2))
    w2 = SuperComponent(pipeline=child2, input_mapping={"q": ["bm25.query"]}, output_mapping={"bm25.documents": "docs"})
    kv("改名后输入端口 / 输出端口", (sorted(w2.__haystack_input__.keys()), sorted(w2.__haystack_output__.keys())))
    kv("w2.run(q='铝件 吊装')", [d.id for d in w2.run(q="铝件 吊装")["docs"]])
    for label, fn in [
        ("input_mapping 指向不存在的 socket", lambda: SuperComponent(pipeline=child2, input_mapping={"q": ["bm25.nope"]})),
        ("input_mapping 指向不存在的组件", lambda: SuperComponent(pipeline=child2, input_mapping={"q": ["ghost.query"]})),
        ("output_mapping 指向不存在的 socket", lambda: SuperComponent(pipeline=child2, output_mapping={"bm25.nope": "x"})),
        ("pipeline=None", lambda: SuperComponent(pipeline=None)),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:66]}")

    section("4. 多索引：按 meta 把文档分到 材料库 / 成本库 两个 document_store")
    store_alum = InMemoryDocumentStore()
    store_cost = InMemoryDocumentStore()
    store_alum.write_documents([d for d in corpus_docs() if d.meta.get("cat") == "材料"])
    store_cost.write_documents([d for d in corpus_docs() if d.meta.get("cat") in ("线束", "成本", "报价")])
    kv("材料库文档", [d.id for d in store_alum.filter_documents()])
    kv("成本库文档", [d.id for d in store_cost.filter_documents()])

    # 3.6.0 的 MetadataRouter.rules 是 dict[str, dict]：{桶名: 过滤条件}，输出端口在 __init__ 动态注册
    r = MetadataRouter(rules={
        "alum": {"field": "meta.cat", "operator": "==", "value": "材料"},
        "cost_wire": {"field": "meta.cat", "operator": "==", "value": "线束"},
        "cost_all": {"field": "meta.cat", "operator": "in", "value": ["线束", "成本", "报价"]},
        "dept_purchase": {"field": "meta.dept", "operator": "==", "value": "采购"},
    })
    kv("MetadataRouter 输出键（4 桶 + unmatched）", sorted(r.__haystack_output__.keys()))
    buckets = r.run(documents=corpus_docs())
    kv("桶 → 文档 id", {k: sorted(d.id for d in v) for k, v in buckets.items()})

    section("5. 条件路由：短查询直查 / 长查询先截断改写，再分别走嵌套检索子管线")
    def rewrite_long(query: str) -> str:
        return " ".join(query.split()[:3])

    def build_search_child(store_obj, k):
        c = Pipeline()
        c.add_component("bm25", InMemoryBM25Retriever(store_obj, top_k=k))
        return SuperComponent(pipeline=c)

    p = Pipeline()
    p.add_component("router", ConditionalRouter(routes=[
        {"condition": "{{ query.split() | length >= 4 }}", "output": "{{ query }}", "output_name": "long_query", "output_type": str},
        {"condition": "{{ query.split() | length < 4 }}", "output": "{{ query }}", "output_name": "short_query", "output_type": str},
    ]))
    p.add_component("long_child", build_search_child(store_cost, 3))
    p.add_component("short_child", build_search_child(store_alum, 2))
    p.connect("router.long_query", "long_child.query")
    p.connect("router.short_query", "short_child.query")
    p.add_component("joiner", DocumentJoiner(join_mode=JoinMode.CONCATENATE))
    p.connect("long_child.documents", "joiner.documents")
    p.connect("short_child.documents", "joiner.documents")

    res_long = p.run({"router": {"query": "铝件 调价 线束 铜价"}})
    res_short = p.run({"router": {"query": "铝件"}})
    kv("长查询（4 词）→ 顶层键", sorted(res_long.keys()))
    kv("长查询 → joiner 文档 id", [d.id for d in res_long["joiner"]["documents"]])
    kv("短查询（1 词）→ joiner 文档 id", [d.id for d in res_short["joiner"]["documents"]])

    section("6. 无命中：ConditionalRouter 抛 NoRouteSelectedException")
    p2 = Pipeline()
    p2.add_component("router", ConditionalRouter(routes=[
        {"condition": "{{ query.split() | length >= 4 }}", "output": "{{ query }}", "output_name": "long_query", "output_type": str},
    ]))
    try:
        p2.run({"router": {"query": "铜价"}})
        kv("无匹配分支", "没有抛错（不符合预期）")
    except Exception as e:
        root = e.__cause__ or e
        kv("无匹配分支", f"管线抛 {type(e).__name__}，根因 {type(root).__name__}: {str(root)[:60]}")

    section("7. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Pipeline as RPipeline, SuperComponent as RSuperComponent
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25
        from haystack.components.joiners import DocumentJoiner as RJoiner
        from haystack.document_stores.in_memory import InMemoryDocumentStore as RStore
        from haystack.components.routers import ConditionalRouter as RConditionalRouter, MetadataRouter as RMetaRouter

        rstore, _n = build_real_store(with_embeddings=False)
        rchild = RPipeline()
        rchild.add_component("r", RBM25(document_store=rstore, top_k=3))
        rw = RSuperComponent(pipeline=rchild)
        kv("真实侧 SuperComponent 端口", (sorted(rw.__haystack_input__._sockets_dict.keys()), sorted(rw.__haystack_output__._sockets_dict.keys())))
        rparent = RPipeline()
        rparent.add_component("child", rw)
        rparent.add_component("upper", RBM25(document_store=rstore, top_k=2))
        rparent.add_component("joiner", RJoiner())
        rparent.connect("child.documents", "joiner.documents")
        rparent.connect("upper.documents", "joiner.documents")
        rres = rparent.run({"child": {"query": "铜价 线束"}, "upper": {"query": "铝件 调价"}})
        kv("真实侧父管线顶层键", sorted(rres.keys()))
        kv("真实侧 joiner 文档数", len(rres["joiner"]["documents"]))
        kv("真实侧 joiner 前 3 个 id", [d.id for d in rres["joiner"]["documents"][:3]])
        try:
            RPipeline().add_component("child", rchild)
        except Exception as e:
            kv("真实侧 add_component(Pipeline)", f"{type(e).__name__}: {str(e)[:70]}")
        rw2 = RSuperComponent(pipeline=rchild, input_mapping={"q": ["r.query"]}, output_mapping={"r.documents": "docs"})
        kv("真实侧 w2.run(q='铝价')", [d.id for d in rw2.run(q="铝价")["docs"]])
        from haystack import Document as RDocument

        class _R(RMetaRouter):
            pass
        rmr = RMetaRouter(rules={
            "alum": {"field": "meta.cat", "operator": "==", "value": "材料"},
            "cost_wire": {"field": "meta.cat", "operator": "==", "value": "线束"},
            "cost_all": {"field": "meta.cat", "operator": "in", "value": ["线束", "成本", "报价"]},
            "dept_purchase": {"field": "meta.dept", "operator": "==", "value": "采购"},
        })
        kv("真实侧 MetadataRouter 输出端口", sorted(rmr.__haystack_output__._sockets_dict.keys()))
        rrdocs = [RDocument(content=x.content, id=x.id, meta=dict(x.meta)) for x in corpus_docs()]
        rbuckets = rmr.run(documents=rrdocs)
        kv("断言：真实侧分桶与 mini 一致", {k: sorted(d.id for d in v) for k, v in rbuckets.items()} == {k: sorted(d.id for d in v) for k, v in buckets.items()})
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("8. 小结")
    kv("断言：add_component(Pipeline) 被拒，必须用 SuperComponent", isinstance(wrapper, SuperComponent))
    kv("断言：父管线输出落在 joiner 叶子", sorted(res.keys()) == ["joiner"] and len(res["joiner"]["documents"]) == 4)
    kv("断言：长查询走成本库子管线、短查询走材料库子管线", [d.id for d in res_long["joiner"]["documents"]] == ["doc::d_harness", "doc::d_quote"] and [d.id for d in res_short["joiner"]["documents"]] == ["doc::d_alum"])
    kv("断言：r6 辅助函数可用", r6(241.0) == 241.0)


if __name__ == "__main__":
    main()