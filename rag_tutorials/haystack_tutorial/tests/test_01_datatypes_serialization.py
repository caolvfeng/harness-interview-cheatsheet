# -*- coding: utf-8 -*-
"""tests/test_01_datatypes_serialization.py

覆盖 Haystack Harness 组成 1「数据基元与序列化」：
  - Document：id 缺省由内容哈希生成、meta/score/embedding、to_dict(flatten=True/False)、from_dict、replace_document
  - ChatMessage：四种角色、text/tool_calls/tool_call_result、to_dict/from_dict 真实同形、错误路径（缺 role / 未知 role）
  - Secret：from_env_var / from_token / resolve_value / to_dict / from_dict（token 不可序列化）
  - StreamingChunk / GeneratedAnswer / ToolCall / ToolCallResult / TextContent
  - yaml_lite：dump_yaml / load_yaml 往返；serialization：default_to_dict / default_from_dict

对应真实源码：haystack/dataclasses/{document,chat_message,answer,streaming_chunk}.py、haystack/utils/auth.py
对应 mini 模块：mini_haystack.datatypes / mini_haystack.yaml_lite / mini_haystack.serialization

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    ChatMessage, ChatRole, Document, GeneratedAnswer, Secret, StreamingChunk, TextContent,
    ToolCall, ToolCallResult, dump_yaml, load_yaml, replace_document,
)


class TestDocument(unittest.TestCase):
    def test_id_default_is_64hex_and_sensitive_to_meta(self):
        d = Document(content="铜价联动条款", meta={"cat": "线束"})
        self.assertRegex(d.id, r"^[0-9a-f]{64}$")
        self.assertNotEqual(d.id, Document(content="铜价联动条款", meta={"cat": "材料"}).id)
        self.assertEqual(d.id, Document(content="铜价联动条款", meta={"cat": "线束"}).id)

    def test_id_explicit(self):
        self.assertEqual(Document(content="x", id="doc::d_harness").id, "doc::d_harness")

    def test_meta_default_empty_dict_and_not_shared(self):
        a, b = Document(content="a"), Document(content="b")
        a.meta["k"] = 1
        self.assertEqual(b.meta, {})

    def test_to_dict_flatten(self):
        d = Document(content="线束报价", id="d1", meta={"cat": "线束"}, score=0.5)
        flat = d.to_dict(flatten=True)
        self.assertEqual(flat["id"], "d1")
        self.assertEqual(flat["content"], "线束报价")
        self.assertEqual(flat["cat"], "线束")
        self.assertNotIn("meta", flat)
        self.assertEqual(flat["score"], 0.5)

    def test_to_dict_unflattened_has_content_and_blob_keys(self):
        d = Document(content="x", id="d1", meta={"cat": "线束"})
        unflat = d.to_dict(flatten=False)
        self.assertIn("content", unflat)
        self.assertIn("blob", unflat)
        self.assertIn("sparse_embedding", unflat)
        self.assertEqual(unflat["meta"], {"cat": "线束"})

    def test_from_dict_roundtrip(self):
        d = Document(content="线束报价", id="d1", meta={"cat": "线束"}, score=0.5, embedding=[0.1, 0.2])
        back = Document.from_dict(d.to_dict(flatten=True))
        self.assertEqual((back.id, back.content, back.meta, back.score, back.embedding), (d.id, d.content, d.meta, d.score, d.embedding))

    def test_replace_document_creates_new(self):
        d = Document(content="a", id="d1", meta={"k": 1})
        d2 = replace_document(d, content="b")
        self.assertEqual(d2.content, "b")
        self.assertEqual(d.content, "a")
        self.assertEqual(d2.id, "d1")

    def test_score_round_float(self):
        d = Document(content="x", score=1)
        self.assertEqual(d.score, 1.0)


class TestChatMessage(unittest.TestCase):
    def test_four_roles(self):
        self.assertEqual(ChatMessage.from_user("q").role, ChatRole.USER)
        self.assertEqual(ChatMessage.from_system("s").role, ChatRole.SYSTEM)
        self.assertEqual(ChatMessage.from_assistant("a").role, ChatRole.ASSISTANT)
        m = ChatMessage.from_tool(tool_result="42", origin=ToolCall(tool_name="calc", arguments={"a": 1}))
        self.assertEqual(m.role, ChatRole.TOOL)
        self.assertEqual(m.tool_call_result.result, "42")

    def test_text_returns_joined_text_contents(self):
        m = ChatMessage.from_user("第一段")
        self.assertEqual(m.text, "第一段")

    def test_tool_call_message(self):
        tc = ToolCall(tool_name="calc_bom", arguments={"m": 1}, id="call_1")
        m = ChatMessage.from_assistant(tool_calls=[tc])
        self.assertEqual(m.tool_calls[0].tool_name, "calc_bom")
        self.assertEqual(m.text, None)

    def test_to_dict_shape(self):
        m = ChatMessage.from_user("q", name="alice", meta={"turn": 1})
        d = m.to_dict()
        self.assertEqual(sorted(d.keys()), ["content", "meta", "name", "role"])
        self.assertEqual(d["role"], "user")
        self.assertEqual(d["content"], [{"text": "q"}])
        self.assertEqual(d["meta"], {"turn": 1})
        self.assertEqual(d["name"], "alice")

    def test_to_dict_tool_call_and_result(self):
        m = ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="t", arguments={"a": 1})])
        block = m.to_dict()["content"][0]
        self.assertIn("tool_call", block)
        self.assertEqual(block["tool_call"]["tool_name"], "t")
        r = ChatMessage.from_tool(tool_result="ok", origin=ToolCall(tool_name="t", arguments={}))
        self.assertIn("tool_call_result", r.to_dict()["content"][0])

    def test_from_dict_roundtrip(self):
        m = ChatMessage.from_assistant("回答", meta={"m": 1})
        back = ChatMessage.from_dict(m.to_dict())
        self.assertEqual((back.role, back.text, back.meta), (m.role, m.text, m.meta))

    def test_from_dict_missing_role_raises_keyerror(self):
        with self.assertRaises(KeyError):
            ChatMessage.from_dict({"content": [{"text": "x"}]})

    def test_from_dict_unknown_role_raises_valueerror(self):
        with self.assertRaises(ValueError):
            ChatMessage.from_dict({"role": "wizard", "content": [{"text": "x"}]})

    def test_text_content_to_dict(self):
        self.assertEqual(TextContent(text="a").to_dict(), {"text": "a"})
        self.assertEqual(TextContent.from_dict({"text": "a"}).text, "a")

    def test_tool_call_roundtrip(self):
        tc = ToolCall(tool_name="t", arguments={"a": 1}, id="1")
        self.assertEqual(ToolCall.from_dict(tc.to_dict()).arguments, {"a": 1})

    def test_tool_call_result_roundtrip(self):
        r = ToolCallResult(result={"price": 12}, origin=ToolCall(tool_name="t", arguments={}), error=False)
        back = ToolCallResult.from_dict(r.to_dict())
        self.assertEqual((back.result, back.error), ({"price": 12}, False))


class TestSecret(unittest.TestCase):
    def test_from_token_repr_hides_value(self):
        s = Secret.from_token("sk-secret-value")
        self.assertNotIn("sk-secret-value", repr(s))
        self.assertNotIn("sk-secret-value", str(s))
        self.assertEqual(s.resolve_value(), "sk-secret-value")

    def test_token_to_dict_raises(self):
        with self.assertRaises(ValueError) as cm:
            Secret.from_token("sk-x").to_dict()
        self.assertIn("Cannot serialize token-based secret", str(cm.exception))

    def test_env_secret_to_dict_and_roundtrip(self):
        s = Secret.from_env_var("MINI_HARNESS_API_KEY")
        d = s.to_dict()
        self.assertEqual(d["type"], "env_var")
        self.assertEqual(d["env_vars"], ["MINI_HARNESS_API_KEY"])
        self.assertTrue(Secret.from_dict(d).to_dict() == d)

    def test_env_resolve_missing(self):
        import os
        os.environ.pop("MINI_HARNESS_NOT_SET_KEY", None)
        s = Secret.from_env_var("MINI_HARNESS_NOT_SET_KEY")
        with self.assertRaises(ValueError):
            s.resolve_value()


class TestOtherDatatypes(unittest.TestCase):
    def test_streaming_chunk(self):
        c = StreamingChunk(content="铜价", index=0, start=True, finish_reason="stop")
        self.assertEqual((c.content, c.start, c.finish_reason), ("铜价", True, "stop"))

    def test_generated_answer(self):
        d = Document(content="x", id="d1")
        a = GeneratedAnswer(data="答[1]", query="q", documents=[d], meta={"model": "mock"})
        self.assertEqual(a.data, "答[1]")
        self.assertEqual(a.documents[0].id, "d1")
        back = GeneratedAnswer.from_dict(a.to_dict())
        self.assertEqual((back.data, back.query), (a.data, a.query))

    def test_generated_answer_default_lists_independent(self):
        a, b = GeneratedAnswer(data="a", query="q"), GeneratedAnswer(data="b", query="q")
        a.documents.append(Document(content="x"))
        self.assertEqual(len(b.documents), 0)


class TestYamlAndSerialization(unittest.TestCase):
    def test_yaml_roundtrip_nested(self):
        data = {"a": 1, "b": [1, 2, 3], "c": {"d": "线束", "e": True, "f": None}, "g": [{"x": 1}, {"x": 2}]}
        self.assertEqual(load_yaml(dump_yaml(data)), data)

    def test_yaml_string_with_colon(self):
        data = {"template": "问题：{{ query }}", "s": "a: b"}
        self.assertEqual(load_yaml(dump_yaml(data)), data)

    def test_yaml_bad_indent_raises(self):
        with self.assertRaises(Exception):
            load_yaml("a:\n  b: 1\n c: 2\n")

    def test_default_to_dict_from_dict(self):
        from mini_haystack import default_to_dict, default_from_dict

        class Dummy:
            def __init__(self, x=1, y="a"):
                self.x, self.y = x, y

        d = default_to_dict(Dummy(x=5), y="b")
        self.assertEqual(d["type"], f"{Dummy.__module__}.Dummy")
        # default_to_dict 只序列化构造时传入的 kwargs（x 用默认值则不出现）
        self.assertEqual(d["init_parameters"], {"y": "b"})
        obj = default_from_dict(Dummy, d)
        self.assertEqual((obj.x, obj.y), (1, "b"))  # 只有显式传入的参数进 init_parameters，x 回落默认值


if __name__ == "__main__":
    unittest.main(verbosity=2)