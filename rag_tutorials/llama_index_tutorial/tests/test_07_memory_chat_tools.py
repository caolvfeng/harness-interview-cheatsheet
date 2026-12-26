# -*- coding: utf-8 -*-
"""tests/test_07_memory_chat_tools.py

覆盖 RAG 组成：
  - 组成 10 记忆：ChatMemoryBuffer 截断与 last_truncated、ChatSummaryMemoryBuffer、
    SimpleComposableMemory 拼接顺序、SimpleChatStore
  - 组成 10 对话引擎：SimpleChatEngine / CondenseQuestionChatEngine / ContextChatEngine
    两轮行为
  - 组成 11 工具：FunctionTool.from_defaults schema 与 call、QueryEngineTool、RetrieverTool、
    ToolMetadata / ToolOutput

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - memory/chat_memory_buffer.py / memory/summary_memory_buffer.py /
    memory/composable_memory.py / storage/chat_store/simple_chat_store.py
  - chat_engine/simple.py / chat_engine/condense_question.py / chat_engine/context.py
  - tools/function_tool.py / tools/query_engine_tool.py / tools/retriever_tool.py / tools/types.py

对应 mini 模块：``mini_llamaindex.memory`` / ``mini_llamaindex.chat_engine`` /
``mini_llamaindex.tools``。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    ChatMessage,
    ChatMemoryBuffer,
    ChatSummaryMemoryBuffer,
    CondenseQuestionChatEngine,
    ContextChatEngine,
    FunctionTool,
    QueryEngineTool,
    RetrieverTool,
    ScriptedLLM,
    SimpleChatEngine,
    SimpleChatStore,
    SimpleComposableMemory,
    TextNode,
    ToolOutput,
    ToolMetadata,
    NodeWithScore,
)


# ───────────────────────────── 组成 10 · ChatMemoryBuffer ─────────────────────────────


class TestChatMemoryBuffer(unittest.TestCase):

    def _messages(self, n: int) -> list[ChatMessage]:
        return [ChatMessage(role="user", content="一二三四五") for i in range(n)]

    def test_put_and_get_all(self):
        memory = ChatMemoryBuffer()
        memory.put_messages(self._messages(2))
        self.assertEqual(len(memory.get_all()), 2)

    def test_keeps_recent_within_budget(self):
        memory = ChatMemoryBuffer(token_limit=10)
        memory.put_messages(self._messages(5))
        kept = memory.get()
        self.assertEqual(len(kept), 2)
        self.assertEqual(memory.last_truncated, 3)
        # 时间顺序保留：旧消息在前（5 条纯 CJK 消息各 5 token，预算 10 留最新 2 条）
        self.assertEqual(kept[0].content, "一二三四五")
        self.assertEqual(kept[-1].content, "一二三四五")

    def test_last_truncated_zero_when_all_fit(self):
        memory = ChatMemoryBuffer(token_limit=100)
        memory.put_messages(self._messages(3))
        memory.get()
        self.assertEqual(memory.last_truncated, 0)

    def test_single_message_over_budget_truncated_not_error(self):
        memory = ChatMemoryBuffer(token_limit=4)
        memory.put(ChatMessage(role="user", content="一二三四五六七八九十"))
        kept = memory.get()
        self.assertEqual(len(kept), 1)
        self.assertLessEqual(len(kept[0].content), 4)
        self.assertEqual(memory.last_truncated, 0)

    def test_set_replaces_history(self):
        memory = ChatMemoryBuffer()
        memory.put_messages(self._messages(2))
        memory.set(self._messages(1))
        self.assertEqual(len(memory.get_all()), 1)

    def test_reset_clears(self):
        memory = ChatMemoryBuffer()
        memory.put_messages(self._messages(2))
        memory.reset()
        self.assertEqual(memory.get_all(), [])

    def test_to_from_dict_roundtrip(self):
        memory = ChatMemoryBuffer(token_limit=500)
        memory.put_messages(self._messages(2))
        restored = ChatMemoryBuffer.from_dict(memory.to_dict())
        self.assertEqual(restored.get_all()[0].content, memory.get_all()[0].content)
        self.assertEqual(restored.token_limit, 500)


class TestChatSummaryMemoryBuffer(unittest.TestCase):

    def test_over_budget_summarizes_oldest(self):
        llm = ScriptedLLM(lambda _p: "历史对话摘要")
        memory = ChatSummaryMemoryBuffer(llm=llm, token_limit=14)
        memory.put_messages([
            ChatMessage(role="user", content="一二三四五"),
            ChatMessage(role="assistant", content="一二三四五"),
            ChatMessage(role="user", content="一二三四五"),
            ChatMessage(role="user", content="最新问题"),
        ])
        kept = memory.get()
        self.assertTrue(memory.included_summary)
        self.assertEqual(kept[0].role, "system")
        self.assertIn("Summary", kept[0].content)
        self.assertGreaterEqual(len(memory.last_summarized), 1)
        self.assertEqual(kept[-1].content, "最新问题")

    def test_within_budget_no_summary(self):
        llm = ScriptedLLM(lambda _p: "不应被调用")
        memory = ChatSummaryMemoryBuffer(llm=llm, token_limit=100)
        memory.put(ChatMessage(role="user", content="短问题"))
        kept = memory.get()
        self.assertFalse(memory.included_summary)
        self.assertEqual(llm.n_calls, 0)
        self.assertEqual(kept[0].content, "短问题")


class TestSimpleComposableMemory(unittest.TestCase):

    def test_secondary_before_primary(self):
        primary = ChatMemoryBuffer()
        secondary = ChatMemoryBuffer()
        primary.put(ChatMessage(role="user", content="主记忆消息"))
        secondary.put(ChatMessage(role="user", content="次记忆消息"))
        composed = SimpleComposableMemory(primary, [secondary])
        messages = composed.get()
        self.assertEqual([m.content for m in messages], ["次记忆消息", "主记忆消息"])

    def test_put_goes_to_primary(self):
        primary = ChatMemoryBuffer()
        secondary = ChatMemoryBuffer()
        composed = SimpleComposableMemory(primary, [secondary])
        composed.put(ChatMessage(role="user", content="新消息"))
        self.assertEqual(len(primary.get_all()), 1)
        self.assertEqual(secondary.get_all(), [])


class TestSimpleChatStore(unittest.TestCase):

    def test_add_and_get_messages(self):
        store = SimpleChatStore()
        store.add_message("s1", ChatMessage(role="user", content="甲"))
        store.add_message("s1", ChatMessage(role="assistant", content="乙"))
        self.assertEqual(len(store.get_messages("s1")), 2)

    def test_missing_key_empty(self):
        self.assertEqual(SimpleChatStore().get_messages("absent"), [])

    def test_delete_messages(self):
        store = SimpleChatStore()
        store.add_message("s1", ChatMessage(role="user", content="甲"))
        store.delete_messages("s1")
        self.assertEqual(store.get_messages("s1"), [])


# ───────────────────────────── 组成 10 · 对话引擎 ─────────────────────────────


class TestSimpleChatEngine(unittest.TestCase):

    def test_two_rounds_keep_history(self):
        def handler(prompt: str) -> str:
            last = prompt.split("\n")[-1]
            return "回复：" + last.split(": ", 1)[-1]

        llm = ScriptedLLM(handler)
        engine = SimpleChatEngine(llm=llm, system_prompt="你是成本助手")
        r1 = engine.chat("线束单价多少")
        r2 = engine.chat("再说说材料")
        self.assertEqual(r1.response, "回复：线束单价多少")
        self.assertEqual(r2.response, "回复：再说说材料")
        # 记忆里保留两轮 user/assistant
        history = engine.memory.get_all()
        self.assertEqual(len(history), 4)
        self.assertEqual(history[0].role, "user")
        self.assertEqual(history[1].role, "assistant")
        self.assertEqual(r1.metadata["system_prompt"], "你是成本助手")

    def test_second_round_prompt_contains_history(self):
        seen: list[str] = []

        def handler(prompt: str) -> str:
            seen.append(prompt)
            return "回答"

        engine = SimpleChatEngine(llm=ScriptedLLM(handler))
        engine.chat("第一轮问题")
        engine.chat("第二轮问题")
        self.assertIn("user: 第一轮问题", seen[1])
        self.assertIn("assistant: 回答", seen[1])


class _StubQueryEngine:
    """桩查询引擎：记录收到的独立问题。"""

    def __init__(self, answer: str = "检索答案") -> None:
        self.answer = answer
        self.queries: list[str] = []

    def query(self, query: str):
        self.queries.append(query)
        from mini_llamaindex import Response

        return Response(response=self.answer, source_nodes=[], metadata={})


class TestCondenseQuestionChatEngine(unittest.TestCase):

    def test_empty_memory_skips_condense(self):
        qe = _StubQueryEngine()
        llm = ScriptedLLM(lambda _p: "被压缩的问题")
        engine = CondenseQuestionChatEngine(qe, ChatMemoryBuffer(), llm)
        resp = engine.chat("原始问题")
        self.assertEqual(resp.metadata["condensed_question"], "原始问题")
        self.assertEqual(qe.queries, ["原始问题"])
        self.assertEqual(llm.n_calls, 0)

    def test_second_round_condenses(self):
        qe = _StubQueryEngine()
        llm = ScriptedLLM(lambda _p: "结合上文的独立问题")
        engine = CondenseQuestionChatEngine(qe, ChatMemoryBuffer(), llm)
        engine.chat("第一轮：线束报价")
        resp = engine.chat("它的材料呢")
        self.assertEqual(resp.metadata["condensed_question"], "结合上文的独立问题")
        self.assertEqual(qe.queries[-1], "结合上文的独立问题")
        # 记忆两轮
        self.assertEqual(len(engine.memory.get_all()), 4)

    def test_reset_clears_memory(self):
        engine = CondenseQuestionChatEngine(_StubQueryEngine(), ChatMemoryBuffer(),
                                            ScriptedLLM(lambda _p: "x"))
        engine.chat("问题")
        engine.reset()
        self.assertEqual(engine.memory.get_all(), [])


class TestContextChatEngine(unittest.TestCase):

    def _stub_retriever(self, nodes: list[NodeWithScore]):
        class _R:
            def retrieve(self, query, filters=None):
                return list(nodes)

        return _R()

    def test_context_in_system_prompt_and_source_nodes(self):
        nodes = [NodeWithScore(node=TextNode(text="线束铜价上浮 5%", node_id="n1"), score=0.9)]
        llm = ScriptedLLM(lambda _p: "结合上下文回答")
        engine = ContextChatEngine(self._stub_retriever(nodes), llm)
        resp = engine.chat("线束成本")
        self.assertIn("Context:", resp.metadata["system_prompt"])
        self.assertIn("[1] 线束铜价上浮 5%", resp.metadata["system_prompt"])
        self.assertEqual(resp.source_nodes, nodes)

    def test_two_rounds_memory(self):
        llm = ScriptedLLM(lambda _p: "回答")
        engine = ContextChatEngine(self._stub_retriever([]), llm)
        engine.chat("第一轮")
        engine.chat("第二轮")
        self.assertEqual(len(engine.memory.get_all()), 4)


# ───────────────────────────── 组成 11 · 工具 ─────────────────────────────


def _sample_fn(a: int, b: str = "默认值") -> str:
    """取两个参数拼接成结果。"""
    return f"{a}-{b}"


class TestFunctionTool(unittest.TestCase):

    def test_metadata_defaults_from_function(self):
        tool = FunctionTool.from_defaults(_sample_fn)
        self.assertEqual(tool.metadata.name, "_sample_fn")
        self.assertEqual(tool.metadata.description, "取两个参数拼接成结果。")

    def test_explicit_name_and_description(self):
        tool = FunctionTool.from_defaults(_sample_fn, name="拼接工具", description="把 a 与 b 拼起来")
        self.assertEqual(tool.name, "拼接工具")
        self.assertEqual(tool.description, "把 a 与 b 拼起来")

    def test_parameter_schema(self):
        tool = FunctionTool.from_defaults(_sample_fn)
        params = tool.metadata.parameters
        self.assertEqual(params["properties"]["a"], {"type": "string"})
        self.assertEqual(params["properties"]["b"], {"type": "string"})
        self.assertEqual(params["required"], ["a"])

    def test_call_returns_tool_output(self):
        tool = FunctionTool.from_defaults(_sample_fn)
        output = tool.call(a=1, b="乙")
        self.assertIsInstance(output, ToolOutput)
        self.assertEqual(output.content, "1-乙")
        self.assertEqual(output.tool_name, "_sample_fn")
        self.assertEqual(output.raw_output, "1-乙")

    def test_tool_metadata_fields(self):
        meta = ToolMetadata(name="t", description="d", parameters={"x": 1})
        self.assertEqual(meta.name, "t")
        self.assertEqual(meta.description, "d")
        self.assertEqual(meta.parameters, {"x": 1})


class TestQueryEngineTool(unittest.TestCase):

    def test_query_engine_property_and_call(self):
        qe = _StubQueryEngine("成本答案")
        tool = QueryEngineTool.from_defaults(qe, name="成本工具", description="查询成本")
        self.assertIs(tool.query_engine, qe)
        output = tool.call("线束价格")
        self.assertIsInstance(output, ToolOutput)
        self.assertEqual(output.content, "成本答案")
        self.assertEqual(output.tool_name, "成本工具")

    def test_tool_output_raw_is_response(self):
        qe = _StubQueryEngine("答案")
        tool = QueryEngineTool.from_defaults(qe, name="t", description="d")
        output = tool.call("q")
        self.assertIsNotNone(output.raw_output)


class TestRetrieverTool(unittest.TestCase):

    def test_retriever_property_and_call_format(self):
        nodes = [
            NodeWithScore(node=TextNode(text="第一段", node_id="n1"), score=0.9),
            NodeWithScore(node=TextNode(text="第二段", node_id="n2"), score=0.8),
        ]

        class _R:
            def retrieve(self, query, filters=None):
                return nodes

        tool = RetrieverTool.from_defaults(_R(), name="检索工具", description="检索节点")
        self.assertIsNotNone(tool.retriever)
        output = tool.call("查询")
        self.assertIn("[1] 第一段", output.content)
        self.assertIn("[2] 第二段", output.content)
        self.assertEqual(output.tool_name, "检索工具")
        self.assertEqual(output.raw_output, nodes)


if __name__ == "__main__":
    unittest.main()
