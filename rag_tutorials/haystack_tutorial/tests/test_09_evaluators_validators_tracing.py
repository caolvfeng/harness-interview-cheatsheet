# -*- coding: utf-8 -*-
"""tests/test_09_evaluators_validators_tracing.py

覆盖组成 8「评测、校验与可观测」：
  - DocumentMRREvaluator：按 id / content 比较、top_k 截断、错误路径（top_k<=0、长度不一致、未知字段）
  - DocumentRecallEvaluator：SINGLE_HIT / MULTI_HIT 的分数计算、非法 mode、top_k
  - AnswerExactMatchEvaluator：逐字比较（不 strip / 不 lower）
  - FaithfulnessEvaluator：MockChatGenerator 返回 JSON，逐题语句打分、缺键/不等长/空语句/raise_on_failure=False
  - JsonSchemaValidator：合法 → validated；非法 → validation_error（带纠错模板）；缺 schema / 空消息报错
  - LoggingTracer：pipeline.run 产生「组件 span 先、pipeline span 后」，span 标签含组件名/类型；set_tracer(None) 关闭

对应真实源码：haystack/components/evaluators/{document_mrr,document_recall,answer_exact_match,faithfulness}.py、
            haystack/components/validators/json_schema.py、haystack/tracing/{tracer,logging_tracer}.py
对应 mini 模块：mini_haystack.evaluators / validators / tracing

运行：python -m unittest discover -s tests -t .
"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_haystack import (  # noqa: E402
    AnswerExactMatchEvaluator, ChatMessage, Document, DocumentMRREvaluator, DocumentRecallEvaluator,
    FaithfulnessEvaluator, JsonSchemaValidator, LoggingTracer, MockChatGenerator, MockTextEmbedder, Pipeline,
    RecallMode,
)


def D(cid: str, content: str | None = None) -> Document:
    return Document(content=content or f"内容-{cid}", id=cid)


class TestMRR(unittest.TestCase):
    def test_mrr_basic(self):
        gt = [[D("a"), D("b")], [D("c")], [D("d")]]
        ret = [[D("a"), D("b")], [D("x"), D("c")], [D("x"), D("y")]]
        out = DocumentMRREvaluator().run(ground_truth_documents=gt, retrieved_documents=ret)
        self.assertEqual(out["individual_scores"], [1.0, 0.5, 0.0])
        self.assertAlmostEqual(out["score"], 0.5)

    def test_top_k_truncation(self):
        gt = [[D("a")]]
        ret = [[D("x"), D("a")]]
        self.assertEqual(DocumentMRREvaluator(top_k=1).run(ground_truth_documents=gt, retrieved_documents=ret)["score"], 0.0)
        self.assertEqual(DocumentMRREvaluator(top_k=2).run(ground_truth_documents=gt, retrieved_documents=ret)["score"], 0.5)

    def test_compare_by_content(self):
        gt = [[Document(content="铜价联动")]]
        ret = [[Document(content="别的", id="1"), Document(content="铜价联动", id="2")]]
        out = DocumentMRREvaluator(document_comparison_field="content").run(ground_truth_documents=gt, retrieved_documents=ret)
        self.assertEqual(out["score"], 0.5)

    def test_error_paths(self):
        with self.assertRaises(ValueError) as cm:
            DocumentMRREvaluator(top_k=0)
        self.assertIn("top_k must be a positive integer or None, got 0.", str(cm.exception))
        with self.assertRaises(ValueError):
            DocumentMRREvaluator(top_k=True)
        with self.assertRaises(ValueError):
            DocumentMRREvaluator().run(ground_truth_documents=[], retrieved_documents=[[D("a")]])
        with self.assertRaises(ValueError):
            DocumentMRREvaluator().run(ground_truth_documents=[[D("a")]], retrieved_documents=[])
        with self.assertRaises(ValueError):
            DocumentMRREvaluator(document_comparison_field="title").run(ground_truth_documents=[[D("a")]], retrieved_documents=[[D("a")]])


class TestRecall(unittest.TestCase):
    def test_single_hit(self):
        gt = [[D("a"), D("b")], [D("c")]]
        ret = [[D("b"), D("a")], [D("d")]]
        out = DocumentRecallEvaluator(mode=RecallMode.SINGLE_HIT).run(ground_truth_documents=gt, retrieved_documents=ret)
        self.assertEqual(out["individual_scores"], [1.0, 0.0])
        self.assertAlmostEqual(out["score"], 0.5)

    def test_multi_hit(self):
        gt = [[D("a"), D("b")], [D("c"), D("d")]]
        ret = [[D("a")], [D("c"), D("d")]]
        out = DocumentRecallEvaluator(mode="multi_hit").run(ground_truth_documents=gt, retrieved_documents=ret)
        self.assertEqual(out["individual_scores"], [0.5, 1.0])
        self.assertAlmostEqual(out["score"], 0.75)

    def test_invalid_mode(self):
        with self.assertRaises(ValueError) as cm:
            DocumentRecallEvaluator(mode="first_hit").run(ground_truth_documents=[[D("a")]], retrieved_documents=[[D("a")]])
        self.assertIn("Unknown recall mode 'first_hit'", str(cm.exception))

    def test_top_k(self):
        gt = [[D("a"), D("b")]]
        ret = [[D("b"), D("a")]]
        self.assertEqual(DocumentRecallEvaluator(mode="multi_hit", top_k=1).run(ground_truth_documents=gt, retrieved_documents=ret)["score"], 0.5)
        self.assertEqual(DocumentRecallEvaluator(top_k=2).run(ground_truth_documents=gt, retrieved_documents=ret)["score"], 1.0)


class TestAEM(unittest.TestCase):
    def test_exact_no_normalization(self):
        out = AnswerExactMatchEvaluator().run(ground_truth_answers=["50", "3.0%", "abc"], predicted_answers=["50%", "3.0%", "ABC"])
        self.assertEqual(out["individual_scores"], [0, 1, 0])
        self.assertAlmostEqual(out["score"], 1 / 3, places=6)

    def test_length_mismatch(self):
        with self.assertRaises(ValueError):
            AnswerExactMatchEvaluator().run(ground_truth_answers=["a"], predicted_answers=["a", "b"])


class TestFaithfulness(unittest.TestCase):
    QS = ["铜价影响线束报价吗？", "质保多久？"]
    CTX = ["铜价上涨推高线束报价[1]。", "整车质保3年[2]。"]
    PRED = ["铜价上涨推高线束报价[1]。", "整车质保10年[2]。"]

    def _judge(self, responses):
        return FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=responses))

    def test_scores(self):
        ev = self._judge([
            '{"statements": ["铜价上涨推高线束报价"], "statement_scores": [1.0]}',
            '{"statements": ["整车质保3年", "质保10年"], "statement_scores": [1.0, 0.0]}',
        ])
        out = ev.run(questions=self.QS, contexts=self.CTX, predicted_answers=self.PRED)
        self.assertEqual(sorted(out.keys()), ["individual_scores", "meta", "results", "score"])
        self.assertEqual(out["individual_scores"], [1.0, 0.5])
        self.assertAlmostEqual(out["score"], 0.75)
        self.assertEqual(sorted(out["meta"][0].keys()), ["finish_reason", "index", "model", "usage"])
        self.assertEqual(out["results"][0]["status"], "evaluated")

    def test_empty_statements_scores_zero(self):
        ev = self._judge(['{"statements": [], "statement_scores": []}', '{"statements": ["x"], "statement_scores": [1.0]}'])
        out = ev.run(questions=self.QS, contexts=self.CTX, predicted_answers=self.PRED)
        self.assertEqual(out["individual_scores"], [0.0, 1.0])
        self.assertEqual(out["results"][0]["status"], "evaluated")

    def test_missing_keys(self):
        ev = self._judge(['{"statements": []}', '{"statements": [], "statement_scores": []}'])
        with self.assertRaises(ValueError) as cm:
            ev.run(questions=self.QS, contexts=self.CTX, predicted_answers=self.PRED)
        self.assertIn("Missing expected keys in JSON", str(cm.exception))

    def test_unequal_lists(self):
        ev = self._judge(['{"statements": ["a", "b"], "statement_scores": [1.0]}', '{"statements": [], "statement_scores": []}'])
        with self.assertRaises(ValueError):
            ev.run(questions=self.QS, contexts=self.CTX, predicted_answers=self.PRED)

    def test_input_validation(self):
        ev = self._judge(["{}", "{}"])
        with self.assertRaises(ValueError):
            ev.run(questions=[], contexts=self.CTX, predicted_answers=self.PRED)
        with self.assertRaises(ValueError):
            ev.run(questions=["q"], contexts=self.CTX, predicted_answers=self.PRED)
        with self.assertRaises(ValueError):
            FaithfulnessEvaluator(chat_generator=None)

    def test_raise_on_failure_false(self):
        # raise_on_failure=False 只兜住「生成 / JSON 解析失败」（返回非 JSON 文本）；结构错误（缺键、不等长）仍直接抛
        ev = FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=["不是 JSON", '{"statements": ["x"], "statement_scores": [1.0]}']), raise_on_failure=False)
        out = ev.run(questions=self.QS, contexts=self.CTX, predicted_answers=self.PRED)
        self.assertEqual(out["results"][0]["status"], "error")
        self.assertEqual(out["meta"][0], {})
        self.assertTrue(math.isnan(out["individual_scores"][0]))
        self.assertEqual(out["score"], 1.0)


class TestValidator(unittest.TestCase):
    SCHEMA = {"type": "object", "properties": {"name": {"type": "string"}, "age": {"type": "integer"}}, "required": ["name", "age"]}

    def test_valid(self):
        out = JsonSchemaValidator(json_schema=self.SCHEMA).run(messages=[ChatMessage.from_assistant('{"name":"x","age":3}')])
        self.assertEqual(sorted(out.keys()), ["validated"])
        self.assertEqual(len(out["validated"]), 1)

    def test_invalid_gives_error_message(self):
        out = JsonSchemaValidator(json_schema=self.SCHEMA).run(messages=[ChatMessage.from_assistant('{"name":"x"}')])
        self.assertIn("validation_error", out)
        msg = out["validation_error"][0]
        self.assertEqual(msg.role.value, "assistant")
        self.assertIn("age", msg.text)

    def test_not_json(self):
        out = JsonSchemaValidator(json_schema=self.SCHEMA).run(messages=[ChatMessage.from_assistant("不是 json")])
        self.assertIn("not a valid JSON object", out["validation_error"][0].text)

    def test_only_last_message_checked(self):
        out = JsonSchemaValidator(json_schema=self.SCHEMA).run(messages=[ChatMessage.from_user("hi"), ChatMessage.from_assistant('{"name":"x","age":3}')])
        self.assertIn("validated", out)

    def test_error_paths(self):
        with self.assertRaises(ValueError):
            JsonSchemaValidator().run(messages=[ChatMessage.from_assistant("{}")])
        with self.assertRaises(ValueError):
            JsonSchemaValidator(json_schema=self.SCHEMA).run(messages=[])


class TestTracing(unittest.TestCase):
    def _pipeline(self) -> Pipeline:
        p = Pipeline()
        p.add_component("emb", MockTextEmbedder(dimension=4))
        p.add_component("emb2", MockTextEmbedder(dimension=4))
        return p

    def _run(self, p: Pipeline) -> None:
        p.run({"emb": {"text": "铜价"}, "emb2": {"text": "铝件"}})

    def test_success_span_hook(self):
        tr = LoggingTracer()
        p = self._pipeline()
        p.set_tracer(tr)
        self._run(p)
        names = [s.tags.get("haystack.component.name") for s in tr.logs]
        self.assertEqual(names[:2], ["emb", "emb2"])
        last = tr.logs[-1]
        self.assertEqual(last.tags["haystack.component.name"], "haystack.pipeline.run")
        self.assertEqual(last.tags["haystack.pipeline.max_runs_per_component"], 100)
        comp_span = tr.logs[0]
        self.assertIn("haystack.component.type", comp_span.tags)

    def test_disable_tracer(self):
        tr = LoggingTracer()
        p = self._pipeline()
        p.set_tracer(tr)
        self._run(p)
        n = len(tr.logs)
        p.set_tracer(None)
        self._run(p)
        self.assertEqual(len(tr.logs), n)

    def test_manual_span(self):
        tr = LoggingTracer()
        with tr.span("manual.op", {"k": "v"}) as span:
            span.set_tag("extra", 1)
            self.assertIs(tr.current_span, span)
        self.assertIsNone(tr.current_span)
        self.assertEqual(tr.logs[-1].operation_name, "manual.op")
        self.assertEqual(tr.logs[-1].tags["extra"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)