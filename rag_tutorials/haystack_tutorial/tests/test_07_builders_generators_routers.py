# -*- coding: utf-8 -*-
"""tests/test_07_builders_generators_routers.py

覆盖组成 6「提示组装、生成与路由」：
  - PromptBuilder：Jinja 渲染、required_variables（"*" / 名单 / None）、variables 名单在 init 时定死、
    run(template=...) 热替换不重算名单
  - ChatPromptBuilder：list[ChatMessage] 模板，输出 prompt 仍是 ChatMessage 列表
  - MockChatGenerator：responses 轮转、response_fn、streaming_callback 分块、tool_calls 回复、meta 字段
  - AnswerBuilder：引用提取（[1]、[2-3] 展开）、return_only_referenced_documents、越界编号静默丢弃、meta 合并
  - MetadataRouter：rules dict 分桶 + unmatched，条件键为 value
  - ConditionalRouter：Jinja 条件路由、output_name、无命中抛 NoRouteSelectedException

对应真实源码：haystack/components/builders/{prompt_builder,chat_prompt_builder,answer_builder}.py、
            haystack/components/generators/chat/mock_chat_generator.py、haystack/components/routers/{metadata_router,conditional_router}.py
对应 mini 模块：mini_haystack.builders / generators / routers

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
    AnswerBuilder, ChatMessage, ChatPromptBuilder, ConditionalRouter, Document, MetadataRouter, MockChatGenerator,
    NoRouteSelectedException, PromptBuilder,
)


class TestPromptBuilder(unittest.TestCase):
    def test_render_with_documents(self):
        tpl = "{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}问题：{{ query }}"
        pb = PromptBuilder(template=tpl)
        out = pb.run(documents=[Document(content="甲", id="1"), Document(content="乙", id="2")], query="铜价影响？")
        self.assertEqual(out["prompt"], "[1] 甲\n[2] 乙\n问题：铜价影响？".replace("\n问题", "\n问题"))

    def test_required_variables_list(self):
        pb = PromptBuilder(template="{{ a }}-{{ b }}", required_variables=["a"])
        self.assertEqual(pb.run(a="x")["prompt"], "x-")
        with self.assertRaises(ValueError):
            pb.run(b="y")

    def test_required_variables_none(self):
        pb = PromptBuilder(template="{{ a }}", required_variables=None)
        self.assertEqual(pb.run()["prompt"], "")

    def test_ports_only_for_template_vars(self):
        pb = PromptBuilder(template="问：{{ query }}", required_variables="*")
        self.assertEqual({"query", "template", "template_variables"} <= set(pb.__haystack_input__.keys()), True)  # 除模板变量外还有热替换入口 template / template_variables

    def test_template_hot_swap_keeps_old_variables(self):
        pb = PromptBuilder(template="问：{{ x }}", required_variables=["x"])
        with self.assertRaises(ValueError):
            pb.run(template="问：{{ y }}", y="铜价")
        pb2 = PromptBuilder(template="问：{{ x }}", required_variables=None)
        self.assertEqual(pb2.run(template="问：{{ y }}", y="铜价")["prompt"], "问：铜价")
        self.assertEqual(pb2.variables, ["x"])

    def test_to_dict_roundtrip(self):
        pb = PromptBuilder(template="问：{{ q }}")
        back = PromptBuilder.from_dict(pb.to_dict())
        self.assertEqual(back.run(q="铜价")["prompt"], "问：铜价")


class TestChatPromptBuilder(unittest.TestCase):
    def test_chat_template(self):
        tpl = [ChatMessage.from_system("你是成本工程师"), ChatMessage.from_user("问题：{{ query }}")]
        cpb = ChatPromptBuilder(template=tpl)
        res = cpb.run(query="铜价影响？")
        self.assertEqual([(m.role.value, m.text) for m in res["prompt"]], [("system", "你是成本工程师"), ("user", "问题：铜价影响？")])

    def test_missing_required(self):
        cpb = ChatPromptBuilder(template=[ChatMessage.from_user("{{ query }}")], required_variables=["query"])
        with self.assertRaises(ValueError):
            cpb.run()


class TestMockChatGenerator(unittest.TestCase):
    def test_responses(self):
        g = MockChatGenerator(responses=["答一", "答二"])
        self.assertEqual(g.run(messages=[ChatMessage.from_user("q")])["replies"][0].text, "答一")
        self.assertEqual(g.run(messages=[ChatMessage.from_user("q")])["replies"][0].text, "答二")

    def test_reply_meta(self):
        r = MockChatGenerator(responses=["ok"], model="mock-model").run(messages=[ChatMessage.from_user("问题")])["replies"][0]
        self.assertEqual(r.role.value, "assistant")
        self.assertEqual(r.meta["model"], "mock-model")
        self.assertIn("usage", r.meta)

    def test_response_fn(self):
        def fn(messages, tools=None):
            return "回声：" + (messages[-1].text or "")

        r = MockChatGenerator(response_fn=fn).run(messages=[ChatMessage.from_user("铜价")])["replies"][0]
        self.assertEqual(r.text, "回声：铜价")

    def test_streaming_callback(self):
        chunks: list = []
        MockChatGenerator(responses=["线束 成本 受铜价影响"]).run(messages=[ChatMessage.from_user("q")], streaming_callback=chunks.append)
        self.assertGreater(len(chunks), 1)
        self.assertEqual("".join(c.content for c in chunks), "线束 成本 受铜价影响")

    def test_tool_call_reply(self):
        from mini_haystack import ToolCall

        r = MockChatGenerator(responses=[ChatMessage.from_assistant(tool_calls=[ToolCall(tool_name="calc", arguments={"a": 1})])]).run(messages=[ChatMessage.from_user("q")])["replies"][0]
        self.assertEqual(r.tool_calls[0].tool_name, "calc")
        self.assertEqual(r.meta.get("finish_reason"), "tool_calls")

    def test_empty_responses_and_fn_raises(self):
        with self.assertRaises(ValueError):
            MockChatGenerator(responses=[])
        with self.assertRaises(ValueError):
            MockChatGenerator(responses=["a"], response_fn=lambda m, t=None: "b")


class TestAnswerBuilder(unittest.TestCase):
    DOCS = [Document(content=c, id=f"d{i+1}") for i, c in enumerate(["甲", "乙", "丙", "丁"])]

    def test_references_basic(self):
        ab = AnswerBuilder(reference_pattern=r"\[(\d+)\]")
        ans = ab.run(query="q", replies=["结论[1]，补充[3]。"], documents=list(self.DOCS))["answers"][0]
        self.assertEqual(ans.data, "结论[1]，补充[3]。")
        self.assertEqual([d.id for d in ans.documents], ["d1", "d3"])
        self.assertEqual([d.meta["referenced"] for d in ans.documents], [True, True])
        self.assertEqual([d.meta["source_index"] for d in ans.documents], [1, 3])  # 1-based 原编号

    def test_no_references_returns_all(self):
        ans = AnswerBuilder().run(query="q", replies=["无引用"], documents=list(self.DOCS))["answers"][0]
        self.assertEqual(len(ans.documents), 4)

    def test_return_only_referenced_false(self):
        ans = AnswerBuilder(reference_pattern=r"\[(\d+)\]", return_only_referenced_documents=False).run(
            query="q", replies=["[1]"], documents=list(self.DOCS)
        )["answers"][0]
        self.assertEqual(len(ans.documents), 4)

    def test_expand_ranges(self):
        ab = AnswerBuilder(reference_pattern=r"\[(\d+)\]", expand_reference_ranges=True)
        ans = ab.run(query="q", replies=["见[1-3]。"], documents=list(self.DOCS))["answers"][0]
        self.assertEqual([d.id for d in ans.documents], ["d1", "d2", "d3"])

    def test_out_of_range_silently_dropped(self):
        ans = AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query="q", replies=["坏引用[9]"], documents=list(self.DOCS))["answers"][0]
        self.assertEqual(ans.documents, [])

    def test_meta_passthrough(self):
        msg = ChatMessage.from_assistant("答[1]", meta={"model": "m", "finish_reason": "stop"})
        ans = AnswerBuilder(reference_pattern=r"\[(\d+)\]").run(query="q", replies=[msg], meta=[msg.meta], documents=list(self.DOCS))["answers"][0]
        self.assertEqual(ans.meta["model"], "m")
        self.assertIn("all_messages", ans.meta)

    def test_multiple_replies_length_mismatch(self):
        with self.assertRaises(ValueError):
            AnswerBuilder().run(query="q", replies=["a", "b"], meta=[{"m": 1}], documents=list(self.DOCS))


class TestMetadataRouter(unittest.TestCase):
    DOCS = [
        Document(content="a", id="1", meta={"cat": "线束", "year": 2026}),
        Document(content="b", id="2", meta={"cat": "材料", "year": 2025}),
        Document(content="c", id="3", meta={"cat": "成本", "year": 2026}),
    ]

    def test_buckets_and_unmatched(self):
        r = MetadataRouter(rules={"wire": {"field": "meta.cat", "operator": "==", "value": "线束"},
                                  "y2025": {"field": "meta.year", "operator": "==", "value": 2025}})
        res = r.run(documents=list(self.DOCS))
        self.assertEqual([d.id for d in res["wire"]], ["1"])
        self.assertEqual([d.id for d in res["y2025"]], ["2"])
        self.assertEqual([d.id for d in res["unmatched"]], ["3"])  # unmatched 仍是 Document 列表

    def test_output_ports(self):
        r = MetadataRouter(rules={"wire": {"field": "meta.cat", "operator": "==", "value": "线束"}})
        self.assertEqual(set(r.__haystack_output__.keys()), {"wire", "unmatched"})


class TestConditionalRouter(unittest.TestCase):
    ROUTES = [
        {"condition": "{{ query | length > 4 }}", "output": "{{ query | upper }}", "output_name": "long_query", "output_type": str},
        {"condition": "{{ True }}", "output": "{{ query }}", "output_name": "short_query", "output_type": str},
    ]

    def test_route_long(self):
        res = ConditionalRouter(routes=[dict(r) for r in self.ROUTES]).run(query="铜价联动条款")
        self.assertEqual(res, {"long_query": "铜价联动条款"})

    def test_route_short(self):
        res = ConditionalRouter(routes=[dict(r) for r in self.ROUTES]).run(query="铜价")
        self.assertEqual(res, {"short_query": "铜价"})

    def test_unconditional_upper(self):
        routes = [{"condition": "{{ True }}", "output": "{{ query | upper }}", "output_name": "q", "output_type": str}]
        self.assertEqual(ConditionalRouter(routes=routes).run(query="abc"), {"q": "ABC"})

    def test_no_route_selected(self):
        routes = [{"condition": "{{ query | length > 10 }}", "output": "{{ query }}", "output_name": "q", "output_type": str}]
        with self.assertRaises(NoRouteSelectedException):
            ConditionalRouter(routes=routes).run(query="短")

    def test_to_dict_roundtrip(self):
        r = ConditionalRouter(routes=[dict(x) for x in self.ROUTES])
        back = ConditionalRouter.from_dict(r.to_dict())
        self.assertEqual(back.run(query="铜价"), {"short_query": "铜价"})


if __name__ == "__main__":
    unittest.main(verbosity=2)