# -*- coding: utf-8 -*-
"""tests/test_04_super_component.py

覆盖「嵌套与复用」：SuperComponent 包装子管线挂进父管线。
  - 默认 input_mapping：子管线未连线输入端口按名分组 {"query": ["r.query"], ...}
  - 默认 output_mapping：叶子输出 {"r.documents": "documents"}
  - 显式映射改名；映射校验（端口不存在 / 组件不存在 / 同名输出冲突 / pipeline=None）
  - 在父管线里 run：把 wrapper 的输入分发到子管线组件，并取回输出
  - 3.6.0 边界：Pipeline.add_component() 不接受 Pipeline（必须用 SuperComponent）

对应真实源码：haystack/core/super_component/super_component.py、haystack/core/pipeline/base.py
对应 mini 模块：mini_haystack.super_component

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    Document, DocumentJoiner, InMemoryBM25Retriever, InMemoryDocumentStore, JoinMode, Pipeline, SuperComponent,
)

DOCS = [
    Document(content="铜价上涨推高线束报价，需看联动条款。", id="d1", meta={"cat": "线束"}),
    Document(content="铝件调价按季度均价结算。", id="d2", meta={"cat": "材料"}),
    Document(content="BOM 成本测算含材料费与工序费。", id="d3", meta={"cat": "成本"}),
]


def _store() -> InMemoryDocumentStore:
    s = InMemoryDocumentStore()
    s.write_documents(DOCS)
    return s


def _child(store=None, top_k=2) -> Pipeline:
    child = Pipeline()
    child.add_component("r", InMemoryBM25Retriever(store or _store(), top_k=top_k))
    return child


class TestDefaults(unittest.TestCase):
    def test_default_mappings(self):
        w = SuperComponent(pipeline=_child())
        self.assertEqual(w.input_mapping, {"query": ["r.query"], "filters": ["r.filters"], "top_k": ["r.top_k"], "scale_score": ["r.scale_score"]})
        self.assertEqual(w.output_mapping, {"r.documents": "documents"})

    def test_dynamic_ports(self):
        w = SuperComponent(pipeline=_child())
        self.assertEqual(set(w.__haystack_input__.keys()), {"query", "filters", "top_k", "scale_score"})
        self.assertEqual(set(w.__haystack_output__.keys()), {"documents"})

    def test_run_direct(self):
        w = SuperComponent(pipeline=_child())
        res = w.run(query="铜价 线束")
        self.assertEqual([d.id for d in res["documents"]], ["d1", "d2"])

    def test_run_with_top_k_override(self):
        w = SuperComponent(pipeline=_child())
        res = w.run(query="铜价 线束", top_k=1)
        self.assertEqual([d.id for d in res["documents"]], ["d1"])


class TestExplicitMappings(unittest.TestCase):
    def test_rename(self):
        w = SuperComponent(pipeline=_child(), input_mapping={"q": ["r.query"]}, output_mapping={"r.documents": "docs"})
        self.assertEqual(set(w.__haystack_input__.keys()), {"q"})
        self.assertEqual(set(w.__haystack_output__.keys()), {"docs"})
        self.assertEqual([d.id for d in w.run(q="铝件 调价")["docs"]], ["d2", "d1"])

    def test_invalid_mappings(self):
        with self.assertRaises(ValueError):
            SuperComponent(pipeline=_child(), input_mapping={"q": ["r.nope"]})
        with self.assertRaises(ValueError):
            SuperComponent(pipeline=_child(), input_mapping={"q": ["ghost.query"]})
        with self.assertRaises(ValueError):
            SuperComponent(pipeline=_child(), output_mapping={"r.nope": "x"})
        with self.assertRaises(ValueError):
            SuperComponent(pipeline=None)

    def test_output_name_conflict(self):
        child = Pipeline()
        s = _store()
        child.add_component("a", InMemoryBM25Retriever(s, top_k=1))
        child.add_component("b", InMemoryBM25Retriever(s, top_k=1))
        with self.assertRaises(ValueError):
            SuperComponent(pipeline=child)  # 两个叶子都叫 documents，默认映射冲突


class TestNestedInParent(unittest.TestCase):
    def test_parent_pipeline_runs_child(self):
        w = SuperComponent(pipeline=_child())
        parent = Pipeline()
        parent.add_component("child", w)
        parent.add_component("upper", InMemoryBM25Retriever(_store(), top_k=1))
        parent.add_component("joiner", DocumentJoiner(join_mode=JoinMode.CONCATENATE))
        parent.connect("child.documents", "joiner.documents")
        parent.connect("upper.documents", "joiner.documents")
        res = parent.run({"child": {"query": "铜价 线束"}, "upper": {"query": "铝件 调价"}})
        ids = [d.id for d in res["joiner"]["documents"]]
        # 执行顺序由调度决定（上支路先跑），joiner 按收到顺序去重拼接
        self.assertEqual(set(ids), {"d1", "d2"})
        self.assertEqual(len(ids), 2)

    def test_pipeline_not_accepted_by_add_component(self):
        parent = Pipeline()
        with self.assertRaises(ValueError):
            parent.add_component("child", _child())

    def test_serialization(self):
        w = SuperComponent(pipeline=_child())
        parent = Pipeline()
        parent.add_component("child", w)
        d = parent.to_dict()
        self.assertEqual(d["components"]["child"]["type"], "mini_haystack.super_component.SuperComponent")
        back = Pipeline.from_dict(d)
        w2 = back.get_component("child")
        # loads 后内存 store 是空的（文档不进 YAML）→ 重灌后结果与原来一致
        self.assertEqual(w2.run(query="铜价 线束")["documents"], [])
        w2.pipeline.get_component("r").document_store.write_documents(DOCS)
        res = back.run({"child": {"query": "铜价 线束"}})
        self.assertEqual([x.id for x in res["child"]["documents"]], ["d1", "d2"])


if __name__ == "__main__":
    unittest.main(verbosity=2)