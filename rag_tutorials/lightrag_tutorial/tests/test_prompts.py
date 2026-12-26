#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_prompts.py —— 覆盖 mini_lightrag.prompts 的模板注册表、占位符提取与渲染校验。

口径：
- ``PROMPT_REGISTRY`` 七类模板；``required_variables`` 去重排序；
- ``render`` 缺变量抛固定文案 ``missing prompt variable: <name>``；
- 各模板补齐变量后渲染不抛异常，分隔符常量与真实侧口径对齐。

全部离线，仅用 unittest 标准库。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demos"))

from mini_lightrag import (  # noqa: E402
    HL_KEYWORD_LABEL,
    EXTRACTION_PROMPT,
    KEYWORDS_DELIMITER,
    KEYWORDS_PROMPT,
    LL_KEYWORD_LABEL,
    MIX_GENERATION_PROMPT,
    PROMPT_REGISTRY,
    RECORD_DELIMITER,
    TUPLE_DELIMITER,
    required_variables,
    render,
)
from mini_lightrag.errors import ValidationError  # noqa: E402


class TestPromptConstants(unittest.TestCase):
    """分隔符与标签常量。"""

    def test_delimiter_values(self) -> None:
        self.assertEqual(TUPLE_DELIMITER, "|")
        self.assertEqual(RECORD_DELIMITER, "##")
        self.assertEqual(KEYWORDS_DELIMITER, ",")

    def test_keyword_labels(self) -> None:
        self.assertEqual(HL_KEYWORD_LABEL, "high-level")
        self.assertEqual(LL_KEYWORD_LABEL, "low-level")


class TestPromptRegistry(unittest.TestCase):
    """注册表模板名与内容引用。"""

    def test_registry_seven_templates(self) -> None:
        self.assertEqual(
            sorted(PROMPT_REGISTRY.keys()),
            [
                "extraction",
                "global_generation",
                "hybrid_generation",
                "keywords",
                "local_generation",
                "mix_generation",
                "naive_generation",
            ],
        )

    def test_registry_values_are_strings(self) -> None:
        for name, template in PROMPT_REGISTRY.items():
            with self.subTest(name=name):
                self.assertIsInstance(template, str)
                self.assertIn("{", template)


class TestRequiredVariables(unittest.TestCase):
    """占位符去重排序口径。"""

    def test_required_variables_sorted_unique(self) -> None:
        vars_ = required_variables(EXTRACTION_PROMPT)
        self.assertEqual(vars_, sorted(set(vars_)))
        self.assertEqual(vars_, ["entity_types", "input_text", "record_delimiter", "tuple_delimiter"])

    def test_keywords_template_variables(self) -> None:
        self.assertEqual(required_variables(KEYWORDS_PROMPT), ["keywords_delimiter", "query"])

    def test_mix_template_variables(self) -> None:
        self.assertEqual(
            required_variables(MIX_GENERATION_PROMPT),
            ["chunk_context", "global_context", "local_context", "query"],
        )

    def test_required_variables_empty_for_plain_text(self) -> None:
        self.assertEqual(required_variables("纯文本无占位符"), [])


class TestRender(unittest.TestCase):
    """模板渲染与缺变量校验。"""

    def test_render_fills_placeholders(self) -> None:
        out = render(KEYWORDS_PROMPT, keywords_delimiter=",", query="冷链专线")
        self.assertIn("冷链专线", out)
        self.assertNotIn("{query}", out)

    def test_missing_variable_fixed_message(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            render(KEYWORDS_PROMPT, keywords_delimiter=",")
        self.assertEqual(str(ctx.exception), "missing prompt variable: query")

    def test_missing_variable_first_in_sorted_order(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            render(MIX_GENERATION_PROMPT)
        self.assertEqual(str(ctx.exception), "missing prompt variable: chunk_context")

    def test_extraction_template_renders(self) -> None:
        out = render(
            EXTRACTION_PROMPT,
            entity_types="organization, person",
            tuple_delimiter="|",
            record_delimiter="##",
            input_text="星舟物流文本",
        )
        self.assertIn("星舟物流文本", out)

    def test_extra_keywords_ignored(self) -> None:
        out = render(KEYWORDS_PROMPT, keywords_delimiter=",", query="q", unused="x")
        self.assertIn("q", out)

    def test_all_registry_templates_render(self) -> None:
        full = {
            "entity_types": "organization",
            "tuple_delimiter": "|",
            "record_delimiter": "##",
            "input_text": "文本",
            "keywords_delimiter": ",",
            "query": "问题",
            "chunk_context": "片段",
            "context_data": "局部上下文",
            "relation_context": "关系上下文",
            "local_context": "局部",
            "global_context": "全局",
        }
        for name, template in PROMPT_REGISTRY.items():
            with self.subTest(name=name):
                out = render(template, **full)
                self.assertNotIn("{", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
