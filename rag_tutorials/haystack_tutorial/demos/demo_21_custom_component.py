#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_21_custom_component.py —— 第 21 章 自定义组件：@component 契约、动态端口与序列化

对应章节：第 21 章（自定义组件）
真实源码：haystack/core/component/{component.py,types.py}、haystack/core/serialization.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_21_custom_component.py

本章关键事实（实测 3.6.0）：
  1. @component 类必须有 run()；输入端口由 run 签名（参数名/注解/默认值）推断，
     输出端口由 @component.output_types(...) 或 component.set_output_types(...) 声明——
     单写 `-> dict[str, str]` 注解并不会生成输出端口（3.6.0 实测 out sockets 为空）。
  2. run 返回 dict：未声明的 key 只告警（stderr 一行 warning）且不传给下游，但仍留在该组件输出里。
  3. 没有 run() 的类 @component 直接抛 ComponentError；没加 @component 的类进不了 Pipeline。
  4. 序列化：默认按 __init__ 参数名反射同名属性；type 是全限定名 __main__.Upper。
     真实侧 Pipeline.loads() 对 __main__ 模块默认拒绝（DeserializationError），需要
     allowed_modules=['__main__'] 或 unsafe=True；mini 不做白名单校验，但签名同形。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import ComponentError, Document, Pipeline, component  # noqa: E402


def tname(t) -> str:
    return getattr(t, "__name__", None) or str(t).replace("typing.", "")


@component
class CostFormatter:
    """自定义组件 1：把检索到的文档拼成带预算上限的成本摘要。"""

    def __init__(self, max_items: int = 2, sep: str = " | "):
        self.max_items = max_items
        self.sep = sep

    @component.output_types(summary=str, count=int)
    def run(self, documents: list[Document], query: str, max_items: int | None = None):
        limit = self.max_items if max_items is None else max_items
        picked = documents[:limit]
        summary = self.sep.join(f"{d.id}:{d.content}" for d in picked)
        return {"summary": f"[{query}] {summary}", "count": len(picked)}


@component
class KeywordBuckets:
    """自定义组件 2：动态输出端口——桶名由构造参数决定。"""

    def __init__(self, buckets: dict[str, list[str]]):
        self.buckets = buckets
        component.set_output_types(self, **{name: list for name in buckets})

    def run(self, text: str, **kwargs: Any):
        return {name: [w for w in keywords if w in text] for name, keywords in self.buckets.items()}


class NotDecorated:
    def run(self, text: str) -> dict:
        return {"out": text}


def main() -> None:
    docs = [
        Document(content="铜价上涨带动线束报价上调。", id="doc::d_harness", meta={"cat": "线束"}),
        Document(content="铝件季度调价机制。", id="doc::d_alum", meta={"cat": "材料"}),
        Document(content="BOM 成本测算口径。", id="doc::d_bom", meta={"cat": "成本"}),
    ]

    section("1. @component 自定义类：run 签名 → 输入端口；output_types → 输出端口")
    fmt = CostFormatter(max_items=2)
    kv("输入端口 (name, type, mandatory?, default)", [(k, tname(s.type), s.is_mandatory, None if s.default_value is None else s.default_value) for k, s in fmt.__haystack_input__.items()])
    kv("输出端口", [(k, s.type.__name__) for k, s in fmt.__haystack_output__.items()])
    out = fmt.run(documents=docs, query="铜价")
    kv("run 返回", out)

    section("2. 塞进 Pipeline：连到下游组件，run 走多跳")
    @component
    class Shout:
        @component.output_types(line=str)
        def run(self, text: str) -> dict:
            return {"line": text.upper()}

    p = Pipeline()
    p.add_component("fmt", fmt)
    p.add_component("shout", Shout())
    p.add_component("buckets", KeywordBuckets({"hit": ["铜价", "线束"], "miss": ["铝件"]}))
    p.connect("fmt.summary", "shout.text")
    p.connect("fmt.summary", "buckets.text")
    kv("连线后的叶子", sorted(p.run({"fmt": {"documents": docs, "query": "铜价"}}).keys()))
    res = p.run({"fmt": {"documents": docs, "query": "铜价", "max_items": 1}})
    kv("fmt 传入 max_items=1 覆盖默认", res["fmt"]["count"])
    kv("shout.line", res["shout"]["line"])
    kv("buckets 输出", res["buckets"])

    section("3. 动态端口组件单独跑：桶名来自构造参数")
    kb = KeywordBuckets({"wire": ["铜价", "线束"], "alum": ["铝件"]})
    kv("动态输出端口", sorted(kb.__haystack_output__.keys()))
    kv("kb.run", kb.run(text="铜价 线束 铝件"))

    section("4. 错误路径：未声明输出键 / 缺 run / 缺注解 / 未加 @component")
    @component
    class Sloppy:
        @component.output_types(good=str)
        def run(self, text: str) -> dict:
            return {"good": text, "typo": "should be dropped"}

    sp = Pipeline()
    sp.add_component("sloppy", Sloppy())
    kv("未声明键：留在叶子输出里", sp.run({"sloppy": {"text": "a"}}))

    for label, fn in [
        ("@component 类缺 run()", lambda: component(type("NoRun", (), {"__init__": lambda self: None}))),
        ("未加 @component 的类进 Pipeline", lambda: Pipeline().add_component("n", NotDecorated())),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:90]}")

    @component
    class NoAnn:
        def run(self, doc):
            return {"x": str(doc)}

    noann_port = next(iter(NoAnn().__haystack_input__.items()))
    kv("run 参数缺类型注解：照样能建组件，端口类型退化为 inspect 空", (noann_port[0], str(noann_port[1].type)))

    section("5. 序列化：to_dict / dumps / loads 与 __main__ 白名单坑")
    data = p.to_dict()
    kv("components.fmt 序列化", data["components"]["fmt"])
    kv("components.buckets 序列化", data["components"]["buckets"])
    text = p.dumps()
    p2 = Pipeline.loads(text)
    kv("mini loads 往返可跑", p2.run({"fmt": {"documents": docs, "query": "铜价"}})["shout"]["line"])

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Pipeline as RPipeline, component as r_component
        from haystack import Document as RDocument

        @r_component
        class RCostFormatter:
            def __init__(self, max_items: int = 2, sep: str = " | "):
                self.max_items = max_items
                self.sep = sep

            @r_component.output_types(summary=str, count=int)
            def run(self, documents: list[RDocument], query: str, max_items: int | None = None):
                limit = self.max_items if max_items is None else max_items
                picked = documents[:limit]
                summary = self.sep.join(f"{d.id}:{d.content}" for d in picked)
                return {"summary": f"[{query}] {summary}", "count": len(picked)}

        rfmt = RCostFormatter(max_items=2)
        kv("真实侧输入端口", [(k, tname(s.type), s.is_mandatory, None if s.default_value is None else s.default_value) for k, s in rfmt.__haystack_input__._sockets_dict.items()])
        kv("真实侧输出端口", [(k, s.type.__name__) for k, s in rfmt.__haystack_output__._sockets_dict.items()])
        rdocs = [RDocument(content=d.content, id=d.id, meta=dict(d.meta)) for d in docs]
        kv("真实侧 run 输出一致", rfmt.run(documents=rdocs, query="铜价") == out)

        @r_component
        class RSloppy:
            @r_component.output_types(good=str)
            def run(self, text: str) -> dict:
                return {"good": text, "typo": "should be dropped"}

        rsp = RPipeline()
        rsp.add_component("sloppy", RSloppy())
        kv("真实侧未声明键输出", rsp.run({"sloppy": {"text": "a"}}))
        rp = RPipeline()
        rp.add_component("fmt", rfmt)
        kv("真实侧 dumps 中 fmt 的 type", rp.to_dict()["components"]["fmt"]["type"])
        rtext = rp.dumps()
        try:
            RPipeline.loads(rtext)
            kv("真实侧 loads（不带白名单）", "成功（与 3.6.0 实测不符）")
        except Exception as e:
            kv("真实侧 loads（不带白名单）", f"{type(e).__name__}: {str(e)[:60]}...")
        rp2 = RPipeline.loads(rtext, allowed_modules=["__main__"])
        kv("真实侧 loads(allowed_modules=['__main__']) 后可跑", rp2.run({"fmt": {"documents": rdocs, "query": "铜价"}}))
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：输入端口来自 run 签名（documents/query/max_items）", sorted(fmt.__haystack_input__.keys()) == ["documents", "max_items", "query"])
    kv("断言：输出端口来自 output_types（count/summary）", sorted(fmt.__haystack_output__.keys()) == ["count", "summary"])
    kv("断言：动态端口按构造参数生成", sorted(kb.__haystack_output__.keys()) == ["alum", "wire"])
    kv("断言：max_items 入参覆盖构造默认值", res["fmt"]["count"] == 1 and "d_alum" not in res["shout"]["line"])


if __name__ == "__main__":
    main()