#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_10_routing_branch.py —— 第 10 章 路由与分支：MetadataRouter 分桶 + ConditionalRouter 条件分支

对应章节：第 10 章（Routing & Branching）
真实源码：haystack/components/routers/metadata_router.py、conditional_router.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_10_routing_branch.py

本章关键事实（已实测）：
  1. MetadataRouter(rules) → {<rule>: [...], ..., "unmatched": [...]}，输出端口在 __init__ 里动态注册；
     一条文档会进入**所有**匹配的规则桶（不是只进第一条），一条都不匹配才进 unmatched。
  2. ConditionalRouter(routes)：condition/output 都是 Jinja2 模板（必须写成 {{ ... }}），按 routes 顺序取
     第一条 condition 为真的路由，只返回 {output_name: value}；无路由命中抛 NoRouteSelectedException。
  3. 管线里「分支未命中」的组件不会运行（缺必填输入的组件不满足就绪条件），结果里只出现命中分支的输出。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_docs, build_mini_store, real_available, dumps  # noqa: E402

from mini_haystack import (  # noqa: E402
    ConditionalRouter, Document, MetadataRouter, NoRouteSelectedException, Pipeline, PromptBuilder,
)

RULES = {
    "wire": {"field": "meta.cat", "operator": "==", "value": "线束"},
    "purchase": {"field": "meta.dept", "operator": "==", "value": "采购"},
    "y2026": {"field": "meta.year", "operator": "==", "value": 2026},
}
ROUTES = [
    {"condition": "{{ query | length > 8 }}", "output": "{{ query }}", "output_name": "long_query", "output_type": str},
    {"condition": "{{ query | length > 0 }}", "output": "{{ query }}", "output_name": "short_query", "output_type": str},
    {"condition": "{{ query | length == 0 }}", "output": "{{ '铜价 线束' }}", "output_name": "empty_query", "output_type": str},
]


def bucket_ids(result: dict) -> dict:
    return {k: [d.id for d in v] for k, v in result.items()}


def run_router(router, q: str) -> dict:
    try:
        return router.run(query=q)
    except Exception as e:  # mini 与真实各有一个 NoRouteSelectedException，按类名判定
        if "NoRouteSelectedException" in type(e).__name__:
            return {"__error__": f"{type(e).__name__}: {str(e)[:56]}"}
        raise


def main() -> None:
    docs = corpus_docs() + [Document(content="其他类目：办公用品采购。", id="doc::d_other", meta={"key": "d_other", "cat": "其他", "dept": "其他", "year": 2024})]

    section("1. MetadataRouter：规则表 → 动态输出端口")
    mrouter = MetadataRouter(rules=RULES)
    kv("输出端口（rules 名 + unmatched）", list(mrouter.__haystack_output__.keys()))
    buckets = mrouter.run(documents=docs)
    kv("分桶结果", bucket_ids(buckets))
    kv("每条文档进入所有匹配桶（d_harness 同时在 3 个桶里）", all("doc::d_harness" in [d.id for d in buckets[k]] for k in ("wire", "purchase", "y2026")))
    kv("unmatched 桶", [d.id for d in buckets["unmatched"]])

    section("2. ConditionalRouter：Jinja 条件模板按顺序取第一条命中")
    crouter = ConditionalRouter(routes=ROUTES)
    kv("输入端口（从模板里提取的自由变量）", sorted(crouter.__haystack_input__.keys()))
    kv("输出端口（各路由的 output_name）", list(crouter.__haystack_output__.keys()))
    queries = ["线束铜价联动机制是什么", "铜价", ""]
    for q in queries:
        kv(f"query={q!r}", run_router(crouter, q))

    section("3. 无路由命中：NoRouteSelectedException")
    strict = ConditionalRouter(routes=[ROUTES[0]])
    kv("只有 long_query 路由 + 短查询", run_router(strict, "铜价"))

    section("4. 管线分支：ConditionalRouter → 两个 PromptBuilder，只跑命中分支")
    p = Pipeline()
    p.add_component("router", ConditionalRouter(routes=ROUTES))
    p.add_component("pb_long", PromptBuilder(template="LONG|{{ query }}", required_variables=["query"]))
    p.add_component("pb_short", PromptBuilder(template="SHORT|{{ query }}", required_variables=["query"]))
    p.connect("router.long_query", "pb_long.query")
    p.connect("router.short_query", "pb_short.query")
    kv("管线默认 outputs（只列叶子）", sorted(p.outputs().keys()))
    kv("说明：router 仍算叶子，因为它的 empty_query 输出没有连线", "router" in p.outputs())
    res_long = p.run({"router": {"query": "线束铜价联动机制是什么"}}, include_outputs_from={"router"})
    kv("长查询 run 结果顶层键", sorted(res_long.keys()))
    kv("长查询命中分支输出", res_long.get("pb_long"))
    res_short = p.run({"router": {"query": "铜价"}})
    kv("短查询 run 结果顶层键", sorted(res_short.keys()))
    kv("短查询命中分支输出", res_short.get("pb_short"))

    section("5. MetadataRouter 错误路径")
    for label, fn in [
        ("空规则表", lambda: MetadataRouter(rules={})),
        ("规则名占用 unmatched", lambda: MetadataRouter(rules={"unmatched": RULES["wire"]})),
        ("路由缺 output_name", lambda: ConditionalRouter(routes=[{"condition": "{{ true }}", "output": "{{ 1 }}"}])) ,
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:70]}")

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.builders import PromptBuilder as RPromptBuilder
        from haystack.components.routers import ConditionalRouter as RCRouter, MetadataRouter as RMRouter
        from haystack.core.pipeline import Pipeline as RPipeline

        rdocs = [RDocument(content=d.content, id=d.id, meta=dict(d.meta)) for d in docs]
        rbuckets = RMRouter(rules=RULES).run(documents=rdocs)
        kv("断言：MetadataRouter 分桶一致", bucket_ids(rbuckets) == bucket_ids(buckets))
        kv("真实侧桶名（即输出端口）", list(rbuckets.keys()))
        rc = RCRouter(routes=ROUTES)
        same = True
        for q in queries:
            r_out = run_router(rc, q)
            m_out = run_router(crouter, q)
            kv(f"断言：ConditionalRouter query={q!r} 一致", r_out == m_out, )
            kv("  真实侧输出", r_out)
            same = same and r_out == m_out
        r_strict = run_router(RCRouter(routes=[ROUTES[0]]), "铜价")
        kv("真实侧 strict 无命中", r_strict)
        kv("断言：真实侧同样抛 NoRouteSelectedException", "NoRouteSelectedException" in r_strict["__error__"])

        rp = RPipeline()
        rp.add_component("router", RCRouter(routes=ROUTES))
        rp.add_component("pb_long", RPromptBuilder(template="LONG|{{ query }}", required_variables=["query"]))
        rp.add_component("pb_short", RPromptBuilder(template="SHORT|{{ query }}", required_variables=["query"]))
        rp.connect("router.long_query", "pb_long.query")
        rp.connect("router.short_query", "pb_short.query")
        r_res_long = rp.run({"router": {"query": "线束铜价联动机制是什么"}}, include_outputs_from={"router"})
        r_res_short = rp.run({"router": {"query": "铜价"}})
        kv("断言：真实管线长查询结果一致", sorted(r_res_long.keys()) == sorted(res_long.keys()) and r_res_long.get("pb_long") == res_long.get("pb_long"))
        kv("断言：真实管线短查询结果一致", sorted(r_res_short.keys()) == sorted(res_short.keys()) and r_res_short.get("pb_short") == res_short.get("pb_short"))
        kv("真实侧长查询顶层键", sorted(r_res_long.keys()))
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：不匹配任何规则的 d_alum 与 d_other 落 unmatched", [d.id for d in buckets["unmatched"]] == ["doc::d_alum", "doc::d_other"])
    kv("断言：长/短查询走不同分支", sorted(res_long.keys()) == ["pb_long"] or "pb_long" in res_long and "pb_short" not in res_long)
    kv("断言：短查询只触发 pb_short", "pb_short" in res_short and "pb_long" not in res_short)


if __name__ == "__main__":
    main()