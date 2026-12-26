#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_29_failure_review.py —— 第 29 章 失败复盘：4 个真实踩坑的「症状 → 复现 → 根因 → 修复 → 回归」

对应章节：第 29 章（故障复盘）
真实源码：haystack/components/builders/prompt_builder.py、haystack/core/pipeline/base.py、
          haystack/components/retrievers/in_memory/bm25_retriever.py、haystack/components/builders/answer_builder.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_29_failure_review.py

复盘四步法（本章统一体例）：
  1) 症状（用户可见现象）  2) 最小复现（几行代码）
  3) 根因（落在哪个机制/默认值/错误路径上）  4) 修复 + 回归断言（防止再犯）

四个案例（全部在 3.6.0 真实侧/mini 侧实测过）：
  A. 检索越权：构造期 filters=ACL + 运行期 filters=业务条件，默认 filter_policy=REPLACE 把 ACL 顶掉。
  B. 模板热替换：PromptBuilder(template=T1, required_variables=["x"])，run(template=T2 用 y) → 仍按旧名单校验，报 Missing required input variables。
  C. 序列化丢数据：mini loads(dumps()) 后 InMemoryDocumentStore 是空的（真实侧靠 shared index 才「看起来还在」）。
  D. 引用越界被静默丢弃（不报错）；组件内异常被 PipelineRuntimeError 包外壳，根因在 __cause__。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, build_mini_store, corpus_docs  # noqa: E402

from mini_haystack import (  # noqa: E402
    AnswerBuilder, ChatMessage, FilterPolicy, InMemoryBM25Retriever, InMemoryDocumentStore, Pipeline,
    PromptBuilder, component,
)

ACL = {"field": "meta.dept", "operator": "==", "value": "采购"}
RUNTIME = {"field": "meta.year", "operator": "==", "value": 2026}


def case_a() -> bool:
    store, _n = build_mini_store(with_embeddings=False)
    q = "铜价 线束 报价 材料 成本 包装"
    bad = InMemoryBM25Retriever(store, top_k=6, filters=ACL).run(query=q, filters=RUNTIME)["documents"]
    leaked = [d.id for d in bad if d.meta.get("dept") != "采购"]
    fixed = InMemoryBM25Retriever(store, top_k=6, filters=ACL, filter_policy=FilterPolicy.MERGE).run(query=q, filters=RUNTIME)["documents"]
    kv("症状：带 ACL 的检索返回了非采购文档", leaked)
    kv("根因：filter_policy 默认 REPLACE，运行期 filters 整体覆盖构造期 ACL", "replace")
    kv("修复：显式 filter_policy=FilterPolicy.MERGE（并传枚举不是字符串）", [d.id for d in fixed])
    return bool(leaked) and all(d.meta.get("dept") == "采购" for d in fixed)


def case_b() -> bool:
    pb = PromptBuilder(template="问：{{ x }}", required_variables=["x"])
    try:
        pb.run(template="问：{{ y }}", y="铜价")
        symptom = "没有报错（不符合预期）"
        ok = False
    except Exception as e:
        symptom = f"{type(e).__name__}: {str(e)[:76]}"
        ok = True
    kv("症状：run(template=新模板) 仍按旧变量名单校验", symptom)
    fixed_a = PromptBuilder(template="问：{{ y }}", required_variables=["y"]).run(y="铜价")
    kv("修复 1：模板与 required_variables 一起换", fixed_a["prompt"])
    pb2 = PromptBuilder(template="问：{{ x }}", required_variables=None)
    out2 = pb2.run(template="问：{{ y }}", y="铜价")
    kv("绕法：required_variables=None（不校验必填）时 run(template=) 能跑通", out2["prompt"])
    kv("但 variables 名单仍是 init 时推断的（不会随 template 变）", str(pb2.variables))
    return ok and fixed_a["prompt"] == "问：铜价"


def case_c() -> bool:
    store, _n = build_mini_store(with_embeddings=False)
    p = Pipeline()
    p.add_component("bm25", InMemoryBM25Retriever(store, top_k=3))
    restored = Pipeline.loads(p.dumps())
    empty = restored.get_component("bm25").document_store.count_documents()
    kv("症状：dumps → loads 后检索返回空（mini）", empty)
    restored.get_component("bm25").document_store.write_documents(corpus_docs())
    after = [d.id for d in restored.run({"bm25": {"query": "铜价 线束"}})["bm25"]["documents"]]
    kv("根因：YAML 只存管线结构与构造参数，不存 InMemoryDocumentStore 里的文档", "structure-only")
    kv("修复：loads 后重新灌数据 / 换持久化 store / 启动时统一 reindex", after)
    return empty == 0 and after == ["doc::d_harness", "doc::d_quote", "doc::d_pred"]


def validate_citations(text: str, n_docs: int) -> list[str]:
    """上线前的引用体检：所有 [n] 必须落在 1..len(documents)。"""
    import re
    return [m for m in re.findall(r"\[(\d+)\]", text) if not (1 <= int(m) <= n_docs)]


def case_d() -> bool:
    docs = corpus_docs()[:2]
    ans = AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query="q", replies=["依据[9]。"], documents=docs)["answers"][0]
    bad_refs = validate_citations(ans.data, len(docs))
    kv("症状：模型编了个不存在的引用 [9]，AnswerBuilder 不报错", [d.id for d in ans.documents])
    kv("根因：_extract_reference_idxs 得到下标 8，取引用文档时按 idx < len(documents) 静默过滤", "silent-drop")
    kv("修复：上线前加 validate_citations 体检（越界引用视为阻断项）", bad_refs)
    fixed_ans = AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query="q", replies=["依据[1]。"], documents=docs)["answers"][0]
    fixed_refs = validate_citations(fixed_ans.data, len(docs))
    kv("修复后：引用均合法", fixed_refs)

    @component
    class Boom:
        @component.output_types(x=str)
        def run(self) -> dict:
            raise KeyError("contract_price_clause")

    bp = Pipeline()
    bp.add_component("boom", Boom())
    try:
        bp.run({"boom": {}})
        outer, cause = "没有报错", None
    except Exception as e:
        outer = f"{type(e).__name__}: {str(e).splitlines()[0]}"
        cause = repr(e.__cause__)
    kv("症状：组件内 KeyError 被包成 PipelineRuntimeError", outer)
    kv("根因追踪：__cause__ 才是原始异常", cause)
    return bad_refs == ["9"] and fixed_refs == [] and "KeyError" in (cause or "") and [d.id for d in fixed_ans.documents] == ["doc::d_harness"]


def main() -> None:
    section("案例 A：检索越权（FilterPolicy 默认 REPLACE）")
    a = case_a()
    section("案例 B：模板热替换后仍按旧 required_variables 校验")
    b = case_b()
    section("案例 C：序列化往返后 InMemory store 是空的（mini 语义；真实侧靠 shared index 掩盖）")
    c = case_c()
    section("案例 D：引用越界被静默丢弃 & 异常外壳")
    d = case_d()

    section("复盘卡（Postmortem 模板：每条故障都必须能落到一个可回归的断言）")
    cards = [
        {"id": "A", "severity": "P0-数据越权", "root": "filter_policy 默认 REPLACE", "fix": "显式 MERGE 枚举", "regression": a},
        {"id": "B", "severity": "P1-模板热更新失效", "root": "run(template=) 不重算 variables", "fix": "一起换 required_variables 或重造组件", "regression": b},
        {"id": "C", "severity": "P1-上线后检索为空", "root": "序列化不含文档", "fix": "启动时 reindex / 持久化 store", "regression": c},
        {"id": "D", "severity": "P1-回答不可信/排障误判", "root": "越界引用按 idx<len(docs) 静默过滤；异常被包壳", "fix": "validate_citations 体检 + 看 __cause__", "regression": d},
    ]
    for card in cards:
        kv(f"卡 {card['id']}", card)

    section("真实侧对照（haystack 3.6.0）：案例 B 的错误文案")
    if real_available():
        from haystack.components.builders import PromptBuilder as RPromptBuilder

        rpb = RPromptBuilder(template="问：{{ x }}", required_variables=["x"])
        try:
            rpb.run(template="问：{{ y }}", y="铜价")
            kv("真实侧 replace-template 行为", "没有报错（与 mini 不一致）")
        except Exception as e:
            kv("真实侧 replace-template 行为", f"{type(e).__name__}: {str(e)[:78]}")
        ok_fix = RPromptBuilder(template="问：{{ y }}", required_variables=["y"]).run(y="铜价")
        kv("真实侧修复后输出", ok_fix)
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("小结")
    kv("断言：4 个案例全部回归通过", a and b and c and d)


if __name__ == "__main__":
    main()