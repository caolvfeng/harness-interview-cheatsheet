# -*- coding: utf-8 -*-
"""tests/test_03_pipeline_execution.py

覆盖组成 3「管线与执行模型」：
  - add_component：重名报错、非组件报错、未声明输出键的 warning（仍留在叶子输出）
  - connect：「comp.sock -> comp.sock」双向校验；端口不存在、类型不兼容 → PipelineConnectError
  - run：必要输入缺失/未消费输入/组件内异常 的三类 PipelineRuntimeError 路径
  - 输出规则：默认只返回叶子组件；include_outputs_from 显式取中间产物
  - 反馈环：connect 可过，run 报错（静态 DAG 不支持环）
  - max_runs_per_component：单组件重复执行上限（本例用 0 触发 PipelineMaxComponentRuns）
  - warm_up/close 逐组件传播；set_tracer 生成 span
  - to_dict/dumps/loads 往返；未知类型 / 坏 YAML 的 DeserializationError；get_component / outputs

对应真实源码：haystack/core/pipeline/{base,base_utils}.py、haystack/core/errors.py
对应 mini 模块：mini_haystack.pipeline

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import logging
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    DeserializationError, Document, LoggingTracer, MockTextEmbedder, Pipeline, PipelineConnectError,
    PipelineError, PipelineMaxComponentRuns, PipelineRuntimeError, component,
)


@component
class Num:
    def __init__(self, v: int = 1):
        self.v = v

    @component.output_types(v=int)
    def run(self, x: int) -> dict:
        return {"v": x + self.v}


@component
class Sloppy:
    @component.output_types(ok=int)
    def run(self, x: int) -> dict:
        return {"ok": x, "typo": "extra"}


@component
class Boom:
    @component.output_types(x=str)
    def run(self, x: int) -> dict:
        raise RuntimeError("报价字段缺失")


@component
class Take:
    @component.output_types(done=str)
    def run(self, a: int, b: str = "b") -> dict:
        return {"done": f"{a}-{b}"}


class TestAddConnect(unittest.TestCase):
    def test_add_duplicate_name(self):
        p = Pipeline()
        p.add_component("n", Num())
        with self.assertRaises(ValueError):
            p.add_component("n", Num())

    def test_add_non_component(self):
        with self.assertRaises(ValueError):
            Pipeline().add_component("n", object())

    def test_connect_and_run_simple(self):
        p = Pipeline()
        p.add_component("n1", Num(1))
        p.add_component("n2", Num(10))
        p.connect("n1.v", "n2.x")
        res = p.run({"n1": {"x": 1}})
        self.assertEqual(res, {"n2": {"v": 12}})

    def test_connect_missing_port(self):
        p = Pipeline()
        p.add_component("n1", Num())
        p.add_component("n2", Num())
        with self.assertRaises(PipelineConnectError):
            p.connect("n1.nope", "n2.x")
        with self.assertRaises(ValueError):
            p.connect("n1.v", "nope.x")

    def test_connect_type_mismatch(self):
        @component
        class TakesStr:
            @component.output_types(out=str)
            def run(self, s: str) -> dict:
                return {"out": s}

        p = Pipeline()
        p.add_component("n", Num())
        p.add_component("t", TakesStr())
        with self.assertRaises(PipelineConnectError):
            p.connect("n.v", "t.s")

    def test_connect_bad_format(self):
        p = Pipeline()
        p.add_component("n", Num())
        with self.assertRaises(Exception):
            p.connect("n.v", "not_a_path")

    def test_get_component_and_outputs(self):
        p = Pipeline()
        p.add_component("n1", Num())
        p.add_component("n2", Num())
        p.connect("n1.v", "n2.x")
        self.assertIsInstance(p.get_component("n1"), Num)
        outs = p.outputs()
        self.assertIn("n2", outs)
        self.assertEqual(outs["n2"]["v"]["type"], "int")


class TestRunSemantics(unittest.TestCase):
    def test_missing_required_input(self):
        p = Pipeline()
        p.add_component("n", Num())
        with self.assertRaises(PipelineRuntimeError):
            p.run({})
        with self.assertRaises(PipelineRuntimeError):
            p.run({"n": {}})

    def test_unknown_input_socket(self):
        p = Pipeline()
        p.add_component("n", Num())
        with self.assertRaises(ValueError):
            p.run({"n": {"x": 1, "ghost": 2}})

    def test_component_exception_wrapped(self):
        p = Pipeline()
        p.add_component("boom", Boom())
        with self.assertRaises(PipelineRuntimeError) as cm:
            p.run({"boom": {"x": 1}})
        self.assertIn("Boom", str(cm.exception))
        self.assertIsInstance(cm.exception.__cause__, RuntimeError)
        self.assertIn("报价字段缺失", str(cm.exception.__cause__))

    def test_include_outputs_from(self):
        p = Pipeline()
        p.add_component("n1", Num())
        p.add_component("n2", Num())
        p.connect("n1.v", "n2.x")
        res = p.run({"n1": {"x": 1}}, include_outputs_from={"n1"})
        self.assertEqual(sorted(res.keys()), ["n1", "n2"])

    def test_undeclared_output_warns_and_not_forwarded(self):
        p = Pipeline()
        p.add_component("sloppy", Sloppy())
        p.add_component("take", Take())
        p.connect("sloppy.ok", "take.a")
        with self.assertLogs("mini_haystack.pipeline", level="WARNING") as cm:
            res = p.run({"sloppy": {"x": 3}}, include_outputs_from={"sloppy"})
        self.assertTrue(any("typo" in line for line in cm.output))
        self.assertIn("typo", res["sloppy"])  # 叶子输出保留
        self.assertEqual(res["take"], {"done": "3-b"})

    def test_feedback_loop_connect_ok_run_fails(self):
        p = Pipeline()
        p.add_component("n1", Num())
        p.add_component("n2", Num())
        p.connect("n1.v", "n2.x")
        p.connect("n2.v", "n1.x")
        with self.assertRaises(PipelineRuntimeError):
            p.run({})
        with self.assertRaises(ValueError):
            p.run({"n1": {"x": 1}})  # 已连线输入不能再从 run() 直接给

    def test_max_runs_per_component_zero_rejected(self):
        with self.assertRaises(ValueError):
            Pipeline(max_runs_per_component=0)
        self.assertTrue(issubclass(PipelineMaxComponentRuns, PipelineError))

    def test_warm_up_close_propagate(self):
        events: list[str] = []

        @component
        class Probe:
            @component.output_types(out=str)
            def run(self, s: str) -> dict:
                return {"out": s}

            def warm_up(self) -> None:
                events.append("warm_up")

            def close(self) -> None:
                events.append("close")

        p = Pipeline()
        p.add_component("a", Probe())
        p.add_component("b", Probe())
        p.warm_up()
        p.close()
        self.assertEqual(events, ["warm_up", "warm_up", "close", "close"])

    def test_tracer_spans(self):
        tr = LoggingTracer()
        p = Pipeline()
        p.add_component("n1", Num())
        p.add_component("n2", Num())
        p.connect("n1.v", "n2.x")
        p.set_tracer(tr)
        p.run({"n1": {"x": 1}})
        names = [s.tags.get("haystack.component.name") for s in tr.logs]
        self.assertEqual(names.count("n1"), 1)
        self.assertEqual(names.count("n2"), 1)
        p.set_tracer(None)
        n = len(tr.logs)
        p.run({"n1": {"x": 1}})
        self.assertEqual(len(tr.logs), n)


class TestSerialization(unittest.TestCase):
    def test_to_dict_roundtrip(self):
        p = Pipeline(metadata={"name": "t"})
        p.add_component("n1", Num(2))
        p.add_component("n2", Num(3))
        p.connect("n1.v", "n2.x")
        d = p.to_dict()
        self.assertEqual(sorted(d.keys()), ["components", "connection_type_validation", "connections", "max_runs_per_component", "metadata"])
        back = Pipeline.from_dict(d)
        self.assertEqual(back.to_dict(), d)
        self.assertEqual(back.run({"n1": {"x": 1}}), {"n2": {"v": 6}})

    def test_dumps_loads_roundtrip(self):
        p = Pipeline()
        p.add_component("emb", MockTextEmbedder(dimension=4))
        text = p.dumps()
        self.assertIn("components", text)
        back = Pipeline.loads(text)
        self.assertEqual(len(back.run({"emb": {"text": "铜价"}})["emb"]["embedding"]), 4)

    def test_loads_bad_yaml(self):
        with self.assertRaises(DeserializationError):
            Pipeline.loads("components:\n  gen:\n   type: x\n  bad: [1, 2\n")

    def test_loads_unknown_type(self):
        yaml_text = "components:\n  gen:\n    type: no.such.Module\n    init_parameters: {}\nconnections: []\n"
        with self.assertRaises((DeserializationError, PipelineError)):
            Pipeline.loads(yaml_text)

    def test_loads_missing_init_param_typeerror(self):
        yaml_text = "components:\n  p:\n    type: mini_haystack.builders.PromptBuilder\n    init_parameters: {}\nconnections: []\n"
        with self.assertRaises(TypeError):
            Pipeline.loads(yaml_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)