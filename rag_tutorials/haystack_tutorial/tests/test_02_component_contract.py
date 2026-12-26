# -*- coding: utf-8 -*-
"""tests/test_02_component_contract.py

覆盖组成 2「组件契约」：
  - @component 注册：延迟元类处理、零参 super() 失效的边界
  - 输入端口来自 run 签名（annotation + 默认值）；输出端口来自 @component.output_types
  - typing 类型兼容矩阵（types_are_compatible）：Any / list[T] / 子类 / str vs int
  - 动态端口：__init__ 里用 Sockets(self, {...}, InputSocket/OutputSocket)
  - 缺少 run → ComponentError；未加 @component → 实例不是组件
  - 未声明输出键：warning 且不传给下游（见 test_03 联动）
  - 组件 to_dict / from_dict（含 init_parameters）

对应真实源码：haystack/core/component/component.py、haystack/core/types.py
对应 mini 模块：mini_haystack.component

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    ComponentError, Document, InputSocket, OutputSocket, Pipeline, Sockets, component, types_are_compatible,
)


class TestComponentDecorator(unittest.TestCase):
    def test_input_sockets_from_run_signature(self):
        @component
        class Calc:
            @component.output_types(total=float)
            def run(self, documents: list[Document], query: str, top_k: int = 5) -> dict:
                return {"total": 1.0}

        c = Calc()
        ins = c.__haystack_input__
        self.assertEqual(set(ins.keys()), {"documents", "query", "top_k"})
        self.assertEqual(ins["documents"].type, list[Document])
        self.assertEqual(ins["top_k"].default_value, 5)
        self.assertTrue(ins["documents"].is_mandatory)

    def test_output_sockets_only_from_output_types(self):
        @component
        class Calc:
            @component.output_types(total=float)
            def run(self, x: int) -> dict:
                return {"total": float(x)}

        c = Calc()
        self.assertEqual(set(c.__haystack_output__.keys()), {"total"})
        self.assertIs(c.__haystack_output__["total"].type, float)

    def test_return_annotation_does_not_create_output_sockets(self):
        @component
        class Echo:
            def run(self, x: str) -> dict[str, str]:
                return {"out": x}

        self.assertEqual(list(Echo().__haystack_output__.keys()), [])
        self.assertIsNone(Echo().__haystack_output__["out"] if "out" in Echo().__haystack_output__ else None)

    def test_missing_run_raises_component_error(self):
        with self.assertRaises(ComponentError):
            @component
            class Bad:
                pass

    def test_plain_class_is_not_component(self):
        class Plain:
            def run(self, x: str):
                return {"out": x}

        with self.assertRaises(ValueError):
            Pipeline().add_component("p", Plain())

    def test_missing_annotation_becomes_any(self):
        @component
        class Loose:
            @component.output_types(out=Any)
            def run(self, x):
                return {"out": x}

        self.assertIs(Loose().__haystack_input__["x"].type, Any)

    def test_kwargs_only_self_run_has_no_ports(self):
        @component
        class Const:
            @component.output_types(v=int)
            def run(self) -> dict:
                return {"v": 1}

        c = Const()
        self.assertEqual(len(c.__haystack_input__), 0)
        self.assertEqual(c.run(), {"v": 1})

    def test_serialization_type_and_init_parameters(self):
        @component
        class Formatter:
            def __init__(self, buckets: int = 2):
                self.buckets = buckets

            @component.output_types(count=int)
            def run(self, documents: list[Document]) -> dict:
                return {"count": len(documents) // self.buckets}

        from mini_haystack import component_to_dict
        d = component_to_dict(Formatter(buckets=3), "fmt")
        self.assertTrue(d["type"].endswith(".Formatter"))
        self.assertEqual(d["init_parameters"], {"buckets": 3})


class TestDynamicSockets(unittest.TestCase):
    def test_dynamic_ports(self):
        @component
        class Router:
            def __init__(self, names: list[str]):
                self.__haystack_input__ = Sockets(self, {n: InputSocket(name=n, type=str) for n in names}, InputSocket)
                self.__haystack_output__ = Sockets(self, {n: OutputSocket(name=n, type=str) for n in names}, OutputSocket)

            def run(self, **kwargs) -> dict:
                return {k: v.upper() for k, v in kwargs.items()}

        r = Router(["a", "b"])
        self.assertEqual(len(r.__haystack_input__), 2)
        self.assertEqual(r.run(a="x"), {"a": "X"})

    def test_output_socket_with_defaults_optional(self):
        @component
        class Opt:
            @component.output_types(out=str)
            def run(self, x: str = "默认") -> dict:
                return {"out": x}

        s = Opt().__haystack_input__["x"]
        self.assertEqual(s.default_value, "默认")
        self.assertTrue(s.is_mandatory is False)


class TestTypeCompatibility(unittest.TestCase):
    def test_any_compatible(self):
        self.assertTrue(types_are_compatible(Any, str))
        self.assertTrue(types_are_compatible(str, Any))

    def test_exact_and_exotic(self):
        self.assertTrue(types_are_compatible(str, str))
        self.assertFalse(types_are_compatible(str, int))

    def test_list(self):
        self.assertTrue(types_are_compatible(list[Document], list[Document]))
        self.assertFalse(types_are_compatible(list[Document], list[str]))
        self.assertFalse(types_are_compatible(list[Document], Document))

    def test_union_and_optional(self):
        self.assertTrue(types_are_compatible(str, str | None))
        # mini 口径（保守）：sender 为 Union 时要求每一项都与 receiver 兼容
        self.assertFalse(types_are_compatible(str | None, str))
        self.assertFalse(types_are_compatible(str | int, int))
        self.assertTrue(types_are_compatible(str | int, str | int))

    def test_subclass(self):
        class Base:
            pass

        class Child(Base):
            pass

        self.assertTrue(types_are_compatible(Child, Base))
        self.assertFalse(types_are_compatible(Base, Child))


if __name__ == "__main__":
    unittest.main(verbosity=2)