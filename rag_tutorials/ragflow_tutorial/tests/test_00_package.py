# -*- coding: utf-8 -*-
"""包级契约：版本号、模块可导入、``__all__`` 导出符号可解析、无 ``__future__`` 导入、docstring 完整。"""
import importlib
import inspect
import unittest
from pathlib import Path

import mini_ragflow

_ROOT = Path(mini_ragflow.__file__).resolve().parent

# 16 个子模块（外加包入口 __init__，共 17 个 .py 文件）
_SUBMODULES = [
    "errors", "entities", "repo", "queue", "deepdoc", "chunker", "embedding",
    "docengine", "retrieval", "llm", "knowledge", "dialog", "workflow",
    "agent", "security", "evalmetrics",
]


class TestPackageVersion(unittest.TestCase):
    def test_version_is_010(self):
        self.assertEqual(mini_ragflow.__version__, "0.1.0")

    def test_package_docstring_contains_name(self):
        self.assertIsNotNone(mini_ragflow.__doc__)
        self.assertIn("mini_ragflow", mini_ragflow.__doc__)


class TestPackageModules(unittest.TestCase):
    def test_seventeen_python_files(self):
        py_files = sorted(_ROOT.glob("*.py"))
        self.assertEqual(len(py_files), 17)

    def test_submodules_importable(self):
        for stem in _SUBMODULES:
            mod = importlib.import_module(f"mini_ragflow.{stem}")
            self.assertIsNotNone(mod, stem)

    def test_module_docstrings_nonempty(self):
        for stem in _SUBMODULES:
            mod = importlib.import_module(f"mini_ragflow.{stem}")
            self.assertTrue(inspect.getdoc(mod), f"模块 {stem} 缺少 docstring")


class TestPackageExports(unittest.TestCase):
    def test_all_symbols_resolve(self):
        for symbol in mini_ragflow.__all__:
            self.assertTrue(hasattr(mini_ragflow, symbol), f"__all__ 中符号 {symbol} 不可 getattr")
            getattr(mini_ragflow, symbol)

    def test_all_symbols_are_strings(self):
        for symbol in mini_ragflow.__all__:
            self.assertIsInstance(symbol, str)

    def test_no_future_annotations_import(self):
        for py_file in _ROOT.glob("*.py"):
            source = py_file.read_text(encoding="utf-8")
            self.assertNotIn("from __future__ import annotations", source, py_file.name)


if __name__ == "__main__":
    unittest.main()
