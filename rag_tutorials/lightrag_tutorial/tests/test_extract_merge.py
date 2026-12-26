#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_extract_merge.py —— 覆盖 mini_lightrag.extract 抽取解析与 mini_lightrag.merge 归并口径。

口径：
- ``parse_extraction_json`` 容忍围栏 / 尾逗号 / 单引号；空响应与坏文本固定文案；
- ``parse_pipe_records`` 竖线记录；``extract_entities_relations`` gleaning 调用次数与负数校验；
- ``normalize_name`` 全角 / 空白 / 大小写；``merge_description`` 去重截断；
- ``merge_entities`` / ``merge_relations`` 归并 source_id、keywords、degree/weight。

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
    Chunk,
    ENTITY_TYPES,
    EXTRACTION_GLEANING_DEFAULT,
    LLMRole,
    RoleLLM,
    ScriptedLLM,
    extract_entities_relations,
    merge_description,
    merge_entities,
    merge_relations,
    normalize_entity_record,
    normalize_name,
    normalize_relation_key,
    parse_extraction_json,
    parse_pipe_records,
)
from mini_lightrag.errors import ExtractionError  # noqa: E402


def _chunk(order: int, text: str) -> Chunk:
    return Chunk(id=f"chk-{order:04d}", content=text, tokens=2, doc_id="doc-x", chunk_order=order)


class TestParseExtractionJson(unittest.TestCase):
    """JSON 抽取产物容错解析。"""

    def test_plain_json(self) -> None:
        text = '{"entities": [{"name": "星舟物流", "type": "organization", "description": "物流企业"}], "relations": []}'
        parsed = parse_extraction_json(text, source_id="chk-0001")
        self.assertEqual(parsed["entities"][0]["name"], "星舟物流")
        self.assertEqual(parsed["entities"][0]["source_id"], "chk-0001")

    def test_json_fence_tolerated(self) -> None:
        text = '```json\n{"entities": [], "relations": [{"src": "A", "tgt": "B"}]}\n```'
        parsed = parse_extraction_json(text)
        self.assertEqual(parsed["relations"][0]["src"], "A")

    def test_trailing_comma_tolerated(self) -> None:
        text = '{"entities": [{"name": "X",}], "relations": [],}'
        parsed = parse_extraction_json(text)
        self.assertEqual(parsed["entities"][0]["name"], "X")

    def test_single_quotes_tolerated(self) -> None:
        text = "{'entities': [{'name': '单引号实体'}], 'relations': []}"
        parsed = parse_extraction_json(text)
        self.assertEqual(parsed["entities"][0]["name"], "单引号实体")

    def test_empty_response_raises_fixed_message(self) -> None:
        with self.assertRaises(ExtractionError) as ctx:
            parse_extraction_json("   ")
        self.assertEqual(str(ctx.exception), "invalid extraction json: empty response")

    def test_bad_text_raises_unrecognized_format(self) -> None:
        with self.assertRaises(ExtractionError) as ctx:
            parse_extraction_json("这既不是 JSON 也不是竖线记录")
        self.assertEqual(str(ctx.exception), "invalid extraction json: unrecognized record format")

    def test_keywords_string_split(self) -> None:
        text = '{"entities": [], "relations": [{"src": "A", "tgt": "B", "keywords": "提供, 设备"}]}'
        rel = parse_extraction_json(text)["relations"][0]
        self.assertEqual(rel["keywords"], ["提供", "设备"])

    def test_default_weight_and_source_id(self) -> None:
        text = '{"entities": [], "relations": [{"src": "A", "tgt": "B", "description": "边"}]}'
        rel = parse_extraction_json(text, source_id="chk-0002")["relations"][0]
        self.assertEqual(rel["weight"], 1.0)
        self.assertEqual(rel["source_id"], "chk-0002")

    def test_non_dict_entity_entries_skipped(self) -> None:
        text = '{"entities": ["x", {"name": "实"}], "relations": []}'
        parsed = parse_extraction_json(text)
        self.assertEqual(len(parsed["entities"]), 1)


class TestParsePipeRecords(unittest.TestCase):
    """竖线分隔记录兜底格式。"""

    def test_entity_record_parsed(self) -> None:
        text = "ENTITY|星舟物流|organization|区域物流企业"
        records = parse_pipe_records(text, "chk-0001")
        self.assertEqual(records["entities"][0]["name"], "星舟物流")
        self.assertEqual(records["entities"][0]["source_id"], "chk-0001")

    def test_relation_record_parsed(self) -> None:
        text = "RELATION|星舟物流|华南冷链专线|开通, 线路|星舟物流开通专线"
        records = parse_pipe_records(text, "chk-0002")
        rel = records["relations"][0]
        self.assertEqual(rel["src"], "星舟物流")
        self.assertEqual(rel["keywords"], ["开通", "线路"])

    def test_empty_lines_skipped(self) -> None:
        records = parse_pipe_records("\n\nENTITY|A|p|d\n", "c")
        self.assertEqual(len(records["entities"]), 1)


class TestExtractFlow(unittest.TestCase):
    """抽取编排：gleaning 轮次与调用次数。"""

    def _role(self, script: list) -> RoleLLM:
        return RoleLLM(
            extract=ScriptedLLM({LLMRole.EXTRACT: list(script)}),
            keywords=ScriptedLLM({LLMRole.KEYWORDS: []}),
            query=ScriptedLLM({LLMRole.QUERY: []}),
            vlm=ScriptedLLM(),
        )

    def test_entity_types_candidate_list(self) -> None:
        self.assertIn("organization", ENTITY_TYPES)
        self.assertIn("technology", ENTITY_TYPES)

    def test_default_gleaning_constant(self) -> None:
        self.assertEqual(EXTRACTION_GLEANING_DEFAULT, 1)

    def test_gleaning_zero_one_call_per_chunk(self) -> None:
        body = '{"entities": [{"name": "A"}], "relations": []}'
        llm = self._role([body, body])
        entities, relations = extract_entities_relations(
            [_chunk(1, "文本一"), _chunk(2, "文本二")], llm, gleaning=0
        )
        self.assertEqual(len(entities), 2)
        self.assertEqual(llm.backend(LLMRole.EXTRACT).token_usage["calls"], 2)

    def test_gleaning_one_two_calls_per_chunk(self) -> None:
        body = '{"entities": [{"name": "A"}], "relations": []}'
        llm = self._role([body, "", body, ""])
        extract_entities_relations([_chunk(1, "文本一"), _chunk(2, "文本二")], llm, gleaning=1)
        self.assertEqual(llm.backend(LLMRole.EXTRACT).token_usage["calls"], 4)

    def test_negative_gleaning_raises(self) -> None:
        llm = self._role([])
        with self.assertRaises(ExtractionError) as ctx:
            extract_entities_relations([_chunk(1, "文本")], llm, gleaning=-1)
        self.assertEqual(str(ctx.exception), "invalid extraction json: gleaning must be non-negative")

    def test_normalize_entity_record_defaults(self) -> None:
        record = normalize_entity_record({"name": "实体"}, "chk-0001")
        self.assertEqual(record["type"], "UNKNOWN")
        self.assertEqual(record["source_id"], "chk-0001")


class TestNormalizeName(unittest.TestCase):
    """名称规范化口径。"""

    def test_lowercased(self) -> None:
        self.assertEqual(normalize_name("StellarWarehouse"), "stellarwarehouse")

    def test_fullwidth_to_halfwidth(self) -> None:
        self.assertEqual(normalize_name("ＡＢＣ"), "abc")

    def test_whitespace_collapsed(self) -> None:
        self.assertEqual(normalize_name("  星舟  物流\t"), "星舟 物流")

    def test_leading_trailing_space_stripped(self) -> None:
        self.assertEqual(normalize_name("  星舟物流 "), "星舟物流")

    def test_none_returns_empty(self) -> None:
        self.assertEqual(normalize_name(None), "")

    def test_nfkc_normalization(self) -> None:
        self.assertEqual(normalize_name("ﬁle"), "file")


class TestMergeDescription(unittest.TestCase):
    """描述合并：句子去重与长度截断。"""

    def test_sentence_dedup(self) -> None:
        merged = merge_description("第一句。第二句。", "第一句。第三句。")
        self.assertEqual(merged, "第一句。 第二句。 第三句。")

    def test_truncation_with_ellipsis(self) -> None:
        merged = merge_description("很长的第一段内容", "第二段补充内容", max_len=10)
        self.assertLessEqual(len(merged), 10)
        self.assertTrue(merged.endswith("…"))

    def test_empty_inputs(self) -> None:
        self.assertEqual(merge_description("", ""), "")


class TestMergeEntities(unittest.TestCase):
    """实体归并口径。"""

    def test_same_normalized_name_merged(self) -> None:
        records = [
            {"name": "星舟物流", "type": "organization", "description": "首段", "source_id": "c1"},
            {"name": "星舟物流 ", "type": "organization", "description": "次段", "source_id": "c2"},
        ]
        merged = merge_entities(records)
        self.assertEqual(len(merged), 1)
        node = merged["星舟物流"]
        self.assertEqual(node.source_id, "c1")
        self.assertIn("首段", node.description)

    def test_empty_name_dropped(self) -> None:
        merged = merge_entities([{"name": "  "}, {"name": "实"}])
        self.assertEqual(list(merged.keys()), ["实"])

    def test_output_sorted_by_name(self) -> None:
        merged = merge_entities([{"name": "B"}, {"name": "A"}, {"name": "C"}])
        self.assertEqual(list(merged.keys()), ["a", "b", "c"])

    def test_merge_relations_keep_first_source(self) -> None:
        records = [
            {"src": "星舟物流", "tgt": "华南冷链专线", "keywords": ["开通"], "description": "首边", "source_id": "c1"},
            {"src": "星舟物流", "tgt": "华南冷链专线", "keywords": ["线路"], "description": "次边", "source_id": "c2"},
        ]
        merged = merge_relations(records)
        self.assertEqual(len(merged), 1)
        rel = next(iter(merged.values()))
        self.assertEqual(rel.source_id, "c1")
        self.assertEqual(rel.keywords, ["开通", "线路"])

    def test_relation_key_directed(self) -> None:
        self.assertEqual(normalize_relation_key("A", "B"), "a->b")
        self.assertEqual(normalize_relation_key("B", "A"), "b->a")

    def test_merge_relations_weight_keeps_max(self) -> None:
        records = [
            {"src": "A", "tgt": "B", "weight": 1.0, "keywords": []},
            {"src": "A", "tgt": "B", "weight": 3.0, "keywords": []},
        ]
        rel = next(iter(merge_relations(records).values()))
        self.assertEqual(rel.weight, 3.0)

    def test_merge_relations_empty_endpoint_dropped(self) -> None:
        merged = merge_relations([{"src": "", "tgt": "B"}])
        self.assertEqual(merged, {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
