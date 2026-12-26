# -*- coding: utf-8 -*-
"""tests/test_01_schema_prompts_llms.py

覆盖 RAG 组成：
  - 组成 1 数据基元 Schema：Node / TextNode / Document / 血缘 / NodeWithScore / QueryBundle
  - 组成 1 Metadata 口径：get_content 与 excluded_*_metadata_keys、hash() 口径
  - 组成 9 提示词：PromptTemplate.format / partial_format
  - 组成 3 LLM 抽象：ChatMessage / CompletionResponse / ChatResponse、ScriptedLLM.calls /
    n_calls、tokenize / count_tokens、MockLLM

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - schema.py                          —— BaseNode / TextNode / Node / Document /
                                         NodeRelationship / RelatedNodeInfo /
                                         NodeWithScore / QueryBundle
  - prompts/base.py                    —— PromptTemplate
  - base/llms/types.py                  —— ChatMessage / CompletionResponse / ChatResponse
  - llms/llm.py                        —— LLM 抽象基类
  - llms/custom.py 轨道 / llms/mock.py  —— ScriptedLLM（CustomLLM 子类轨道）/ MockLLM

对应 mini 模块：``mini_llamaindex.schema`` / ``mini_llamaindex.prompts`` /
``mini_llamaindex.llms``。

运行（默认 3.13，无第三方包）：
    python -m unittest discover -s tests -t . -v
"""
from __future__ import annotations

import hashlib
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    BaseNode,
    ChatMessage,
    CompletionResponse,
    ChatResponse,
    Document,
    LLM,
    MockLLM,
    Node,
    NodeRelationship,
    NodeWithScore,
    PromptTemplate,
    QueryBundle,
    RelatedNodeInfo,
    ScriptedLLM,
    TextNode,
    count_tokens,
)
from mini_llamaindex.llms import tokenize  # noqa: E402


# ───────────────────────────── 组成 1 · Node / Document 基础契约 ─────────────────────────────


class TestBaseNodeBasics(unittest.TestCase):
    """BaseNode 字段默认值、node_id 口径与子类 class_name。"""

    def test_default_node_id_is_uuid4_string(self):
        node = BaseNode(text="abc")
        self.assertIsInstance(node.node_id, str)
        # uuid4 带连字符，共 36 字符
        self.assertEqual(len(node.node_id), 36)
        self.assertRegex(node.node_id, r"^[0-9a-f-]{36}$")

    def test_explicit_node_id_kept(self):
        node = BaseNode(node_id="fixed-id", text="abc")
        self.assertEqual(node.node_id, "fixed-id")

    def test_metadata_and_excluded_keys_copied(self):
        meta = {"cat": "线束", "price": 12}
        node = BaseNode(text="x", metadata=meta,
                        excluded_llm_metadata_keys=["price"])
        self.assertEqual(node.metadata, meta)
        # 构造后的 dict 改动不回写节点
        meta["cat"] = "材料"
        self.assertEqual(node.metadata["cat"], "线束")
        self.assertEqual(node.excluded_llm_metadata_keys, ["price"])
        self.assertEqual(node.excluded_embed_metadata_keys, [])

    def test_subclass_class_name(self):
        self.assertEqual(BaseNode.class_name(), "BaseNode")
        self.assertEqual(TextNode.class_name(), "TextNode")
        self.assertEqual(Node.class_name(), "Node")
        self.assertEqual(Document.class_name(), "Document")

    def test_empty_metadata_defaults(self):
        node = BaseNode(text="x")
        self.assertEqual(node.metadata, {})
        self.assertEqual(node.relationships, {})
        self.assertEqual(node.excluded_embed_metadata_keys, [])
        self.assertEqual(node.excluded_llm_metadata_keys, [])


class TestNodeRelationships(unittest.TestCase):
    """血缘快捷属性：SOURCE / PREVIOUS / NEXT / PARENT / CHILD。"""

    def _make_node_with_source(self, source_id: str) -> TextNode:
        node = TextNode(text="child")
        node.relationships[NodeRelationship.SOURCE] = RelatedNodeInfo(node_id=source_id)
        return node

    def test_source_node_and_ref_doc_id(self):
        node = self._make_node_with_source("doc-1")
        self.assertEqual(node.source_node.node_id, "doc-1")
        self.assertEqual(node.ref_doc_id, "doc-1")

    def test_ref_doc_id_none_without_source(self):
        node = TextNode(text="x")
        self.assertIsNone(node.source_node)
        self.assertIsNone(node.ref_doc_id)

    def test_prev_next_parent_quick_properties(self):
        node = TextNode(text="mid")
        node.relationships[NodeRelationship.PREVIOUS] = RelatedNodeInfo(node_id="p")
        node.relationships[NodeRelationship.NEXT] = RelatedNodeInfo(node_id="n")
        node.relationships[NodeRelationship.PARENT] = RelatedNodeInfo(node_id="par")
        self.assertEqual(node.prev_node.node_id, "p")
        self.assertEqual(node.next_node.node_id, "n")
        self.assertEqual(node.parent_node.node_id, "par")

    def test_child_nodes_is_list(self):
        parent = TextNode(text="parent")
        child_a = RelatedNodeInfo(node_id="ca")
        child_b = RelatedNodeInfo(node_id="cb")
        parent.relationships[NodeRelationship.CHILD] = [child_a, child_b]
        self.assertEqual([c.node_id for c in parent.child_nodes], ["ca", "cb"])

    def test_child_nodes_empty_when_no_child(self):
        node = TextNode(text="x")
        self.assertEqual(node.child_nodes, [])


# ───────────────────────────── 组成 1 · metadata / content / hash ─────────────────────────────


class TestMetadataContent(unittest.TestCase):
    """get_metadata_str / get_content / excluded 键 / hash 口径。"""

    def _node(self) -> TextNode:
        return TextNode(
            text="正文内容",
            metadata={"cat": "线束", "price": 12},
            excluded_llm_metadata_keys=["price"],
            excluded_embed_metadata_keys=["cat"],
        )

    def test_get_metadata_str_all(self):
        node = self._node()
        s = node.get_metadata_str(mode="all")
        self.assertIn("cat: 线束", s)
        self.assertIn("price: 12", s)

    def test_get_metadata_str_llm_excludes_price(self):
        node = self._node()
        s = node.get_metadata_str(mode="llm")
        self.assertIn("cat: 线束", s)
        self.assertNotIn("price", s)

    def test_get_metadata_str_embed_excludes_cat(self):
        node = self._node()
        s = node.get_metadata_str(mode="embed")
        self.assertNotIn("cat", s)
        self.assertIn("price: 12", s)

    def test_get_metadata_str_none_is_empty(self):
        node = self._node()
        self.assertEqual(node.get_metadata_str(mode="none"), "")

    def test_get_content_none_mode_is_text_only(self):
        node = self._node()
        self.assertEqual(node.get_content(metadata_mode="none"), "正文内容")

    def test_get_content_all_prepends_metadata(self):
        node = self._node()
        content = node.get_content(metadata_mode="all")
        self.assertTrue(content.endswith("正文内容"))
        self.assertIn("cat: 线束", content)
        self.assertIn("\n\n", content)

    def test_get_content_empty_metadata_returns_text(self):
        node = TextNode(text="纯正文")
        self.assertEqual(node.get_content(), "纯正文")

    def test_hash_only_text_md5(self):
        node = TextNode(text="同样的正文")
        expect = hashlib.md5("同样的正文".encode("utf-8")).hexdigest()
        self.assertEqual(node.hash(), expect)

    def test_hash_stable_for_same_text_diff_node(self):
        a = TextNode(text="x")
        b = TextNode(text="x")
        self.assertEqual(a.hash(), b.hash())

    def test_hash_differs_for_diff_text(self):
        a = TextNode(text="x")
        b = TextNode(text="y")
        self.assertNotEqual(a.hash(), b.hash())

    def test_as_related_node_info_carries_hash_and_type(self):
        node = TextNode(node_id="n1", text="正文")
        info = node.as_related_node_info()
        self.assertIsInstance(info, RelatedNodeInfo)
        self.assertEqual(info.node_id, "n1")
        self.assertEqual(info.node_type, "TextNode")
        self.assertEqual(info.hash, node.hash())
        self.assertEqual(info.metadata, {})


class TestNodeSerialization(unittest.TestCase):
    """to_dict / from_dict 往返与子类回选。"""

    def test_round_trip_text_node(self):
        node = TextNode(node_id="n1", text="正文", metadata={"cat": "线束"})
        data = node.to_dict()
        restored = BaseNode.from_dict(data)
        self.assertIsInstance(restored, TextNode)
        self.assertEqual(restored.node_id, "n1")
        self.assertEqual(restored.text, "正文")
        self.assertEqual(restored.metadata, {"cat": "线束"})

    def test_round_trip_document(self):
        doc = Document(node_id="d1", text="文档正文", metadata={"cat": "材料"})
        restored = BaseNode.from_dict(doc.to_dict())
        self.assertIsInstance(restored, Document)
        self.assertEqual(restored.node_id, "d1")

    def test_to_dict_contains_expected_keys(self):
        node = TextNode(text="x", metadata={"k": "v"})
        data = node.to_dict()
        for key in ("class_name", "node_id", "text", "metadata", "relationships",
                    "excluded_embed_metadata_keys", "excluded_llm_metadata_keys"):
            self.assertIn(key, data)

    def test_relationships_round_trip(self):
        node = TextNode(text="x")
        node.relationships[NodeRelationship.SOURCE] = RelatedNodeInfo(node_id="doc-9")
        restored = BaseNode.from_dict(node.to_dict())
        self.assertEqual(restored.source_node.node_id, "doc-9")


# ───────────────────────────── 组成 1 · NodeWithScore / QueryBundle ─────────────────────────────


class TestNodeWithScoreAndQueryBundle(unittest.TestCase):

    def test_node_with_score_default_score_none(self):
        node = TextNode(text="x")
        nws = NodeWithScore(node=node)
        self.assertIs(nws.node, node)
        self.assertIsNone(nws.score)

    def test_node_with_score_explicit_score(self):
        nws = NodeWithScore(node=TextNode(text="x"), score=0.82)
        self.assertEqual(nws.score, 0.82)

    def test_query_bundle_default_embedding_strs(self):
        bundle = QueryBundle(query_str="线束多少钱")
        self.assertEqual(bundle.query_str, "线束多少钱")
        self.assertEqual(bundle.embedding_strs, ["线束多少钱"])
        self.assertIsNone(bundle.embedding)

    def test_query_bundle_keeps_explicit_embedding_strs(self):
        bundle = QueryBundle(query_str="q", embedding_strs=["假设文档", "原问题"])
        self.assertEqual(bundle.embedding_strs, ["假设文档", "原问题"])

    def test_query_bundle_embedding_field(self):
        bundle = QueryBundle(query_str="q", embedding=[0.1, 0.2])
        self.assertEqual(bundle.embedding, [0.1, 0.2])


# ───────────────────────────── 组成 9 · PromptTemplate ─────────────────────────────


class TestPromptTemplate(unittest.TestCase):

    def test_template_property(self):
        tpl = PromptTemplate("Hello {name}")
        self.assertEqual(tpl.template, "Hello {name}")

    def test_format_fills_placeholders(self):
        tpl = PromptTemplate("Query: {query_str} Context: {context_str}")
        out = tpl.format(query_str="问题", context_str="上下文")
        self.assertIn("Query: 问题", out)
        self.assertIn("Context: 上下文", out)

    def test_format_missing_placeholder_kept(self):
        tpl = PromptTemplate("{a} and {b}")
        out = tpl.format(a="甲")
        self.assertEqual(out, "甲 and {b}")

    def test_partial_format_returns_new_template(self):
        tpl = PromptTemplate("{a}-{b}")
        partial = tpl.partial_format(a="甲")
        self.assertIsInstance(partial, PromptTemplate)
        self.assertEqual(partial.format(b="乙"), "甲-乙")
        # 原模板不被修改
        self.assertEqual(tpl.format(a="甲", b="乙"), "甲-乙")

    def test_partial_format_missing_kept(self):
        tpl = PromptTemplate("{a}{b}")
        partial = tpl.partial_format(a="甲")
        self.assertIn("{b}", partial.template)

    def test_format_repeated_placeholder(self):
        tpl = PromptTemplate("重复 {x} {x}")
        self.assertEqual(tpl.format(x="v"), "重复 v v")


# ───────────────────────────── 组成 3 · LLM 抽象与脚本化模型 ─────────────────────────────


class TestLLMDataclasses(unittest.TestCase):

    def test_chat_message_fields(self):
        msg = ChatMessage(role="user", content="你好")
        self.assertEqual(msg.role, "user")
        self.assertEqual(msg.content, "你好")

    def test_completion_response(self):
        resp = CompletionResponse(text="答案")
        self.assertEqual(resp.text, "答案")

    def test_chat_response_wraps_message(self):
        msg = ChatMessage(role="assistant", content="回复")
        resp = ChatResponse(message=msg)
        self.assertIs(resp.message, msg)

    def test_llm_base_raises(self):
        llm = LLM()
        with self.assertRaises(NotImplementedError):
            llm.complete("x")
        with self.assertRaises(NotImplementedError):
            llm.chat([ChatMessage(role="user", content="x")])


class TestTokenizeCountTokens(unittest.TestCase):

    def test_tokenize_lowercases_and_keeps_words(self):
        self.assertEqual(tokenize("Hello World 123"), ["hello", "world", "123"])

    def test_tokenize_cjk_single_char(self):
        self.assertEqual(tokenize("线束成本"), ["线", "束", "成", "本"])

    def test_tokenize_strips_punctuation_and_space(self):
        self.assertEqual(tokenize("hello, world!"), ["hello", "world"])

    def test_count_tokens_matches_tokenize_len(self):
        text = "BOM 成本测算 电子电器 占比 35%"
        self.assertEqual(count_tokens(text), len(tokenize(text)))

    def test_count_tokens_empty(self):
        self.assertEqual(count_tokens(""), 0)


class TestScriptedLLM(unittest.TestCase):

    def test_complete_records_prompt_and_returns_text(self):
        llm = ScriptedLLM(lambda prompt: f"echo:{prompt}")
        resp = llm.complete("给我答案")
        self.assertIsInstance(resp, CompletionResponse)
        self.assertEqual(resp.text, "echo:给我答案")
        self.assertEqual(llm.calls, ["给我答案"])
        self.assertEqual(llm.n_calls, 1)

    def test_calls_is_read_only_copy(self):
        llm = ScriptedLLM(lambda _p: "x")
        llm.complete("a")
        calls = llm.calls
        calls.append("篡改")
        self.assertEqual(llm.calls, ["a"])

    def test_chat_joins_messages_role_content(self):
        llm = ScriptedLLM(lambda prompt: "ok")
        resp = llm.chat([
            ChatMessage(role="system", content="系统"),
            ChatMessage(role="user", content="问题"),
        ])
        self.assertIsInstance(resp, ChatResponse)
        self.assertEqual(resp.message.role, "assistant")
        self.assertEqual(resp.message.content, "ok")
        self.assertEqual(llm.calls, ["system: 系统\nuser: 问题"])

    def test_n_calls_increments_across_tracks(self):
        llm = ScriptedLLM(lambda _p: "x")
        llm.complete("a")
        llm.chat([ChatMessage(role="user", content="b")])
        self.assertEqual(llm.n_calls, 2)

    def test_custom_name(self):
        llm = ScriptedLLM(lambda _p: "x", name="offline-1")
        self.assertEqual(llm.name, "offline-1")

    def test_handler_receives_complete_prompt(self):
        seen = []

        def handler(prompt: str) -> str:
            seen.append(prompt)
            return "固定回复"

        llm = ScriptedLLM(handler)
        llm.complete("prompt-1")
        self.assertEqual(seen, ["prompt-1"])


class TestMockLLM(unittest.TestCase):

    def test_mock_returns_eight_texts(self):
        llm = MockLLM()
        resp = llm.complete("任意 prompt")
        self.assertEqual(resp.text, " ".join(["text"] * 8))

    def test_mock_chat_also_texts(self):
        llm = MockLLM()
        resp = llm.chat([ChatMessage(role="user", content="hi")])
        self.assertEqual(resp.message.content, " ".join(["text"] * 8))

    def test_mock_does_not_accept_handler(self):
        # MockLLM 契约不接收 handler 位置参数
        llm = MockLLM()
        self.assertEqual(llm.n_calls, 0)


if __name__ == "__main__":
    unittest.main()
