# -*- coding: utf-8 -*-
"""test_05_judge.py —— judge.py：TokenUsage / ScriptedJudge 优先级 / HashEmbedding / cosine。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.errors import JudgeScriptExhausted, ValidationError  # noqa: E402
from mini_ragas.judge import (  # noqa: E402
    HashEmbedding,
    ScriptedJudge,
    TokenUsage,
    cosine,
)


class TestTokenUsage(unittest.TestCase):
    def test_defaults(self) -> None:
        usage = TokenUsage()
        self.assertEqual(usage.input_tokens, 0)
        self.assertEqual(usage.output_tokens, 0)
        self.assertEqual(usage.model, "")

    def test_total_tokens(self) -> None:
        usage = TokenUsage(3, 5, model="gpt-x")
        self.assertEqual(usage.total_tokens, 8)

    def test_add_same_model(self) -> None:
        a = TokenUsage(2, 3, model="m1")
        b = TokenUsage(4, 1, model="m1")
        total = a + b
        self.assertEqual((total.input_tokens, total.output_tokens), (6, 4))
        self.assertEqual(total.model, "m1")

    def test_add_different_model_raises(self) -> None:
        a = TokenUsage(1, 1, model="m1")
        b = TokenUsage(1, 1, model="m2")
        with self.assertRaises(ValidationError) as ctx:
            a + b
        self.assertIn("cannot add token usage for different models", str(ctx.exception))

    def test_to_dict(self) -> None:
        usage = TokenUsage(2, 3, model="m")
        self.assertEqual(usage.to_dict(), {
            "input_tokens": 2, "output_tokens": 3, "model": "m", "total_tokens": 5,
        })


class TestScriptedJudgePriority(unittest.TestCase):
    def test_pair_bucket_first(self) -> None:
        judge = ScriptedJudge({
            ("r", "k"): ["pair"],
            "r": ["role"], "k": ["key"],
        })
        self.assertEqual(judge.generate(role="r", key="k"), "pair")

    def test_key_bucket_second(self) -> None:
        judge = ScriptedJudge({"r": ["role"], "k": ["key"]})
        self.assertEqual(judge.generate(role="r", key="k"), "key")

    def test_role_bucket_third(self) -> None:
        judge = ScriptedJudge({"r": ["role"]})
        self.assertEqual(judge.generate(role="r", key="k"), "role")

    def test_order_list_last(self) -> None:
        judge = ScriptedJudge(["first", "second"])
        self.assertEqual(judge.generate(), "first")
        self.assertEqual(judge.generate(), "second")

    def test_pair_consumes_per_key(self) -> None:
        judge = ScriptedJudge({("r", "0"): ["a"], ("r", "1"): ["b"]})
        self.assertEqual(judge.generate(role="r", key="0"), "a")
        self.assertEqual(judge.generate(role="r", key="1"), "b")

    def test_call_count_increments(self) -> None:
        judge = ScriptedJudge(["x", "y"])
        judge.generate()
        judge.generate()
        self.assertEqual(judge.call_count, 2)

    def test_respond_alias(self) -> None:
        judge = ScriptedJudge(["hello"])
        self.assertEqual(judge.respond("p"), "hello")

    def test_remaining(self) -> None:
        judge = ScriptedJudge({"r": ["a", "b"]})
        self.assertEqual(judge.remaining(), 2)
        judge.generate(role="r")
        self.assertEqual(judge.remaining(), 1)


class TestScriptedJudgeExhaustion(unittest.TestCase):
    def test_exhausted_raises(self) -> None:
        judge = ScriptedJudge(["only"])
        judge.generate()
        with self.assertRaises(JudgeScriptExhausted) as ctx:
            judge.generate()
        self.assertIn("judge script exhausted", str(ctx.exception))

    def test_exhausted_message_carries_context(self) -> None:
        judge = ScriptedJudge({"r": ["x"]})
        judge.generate(role="r")
        with self.assertRaises(JudgeScriptExhausted) as ctx:
            judge.generate(role="goal_accuracy", key="goal")
        message = str(ctx.exception)
        self.assertIn("goal_accuracy", message)
        self.assertIn("goal", message)

    def test_exhausted_pair_falls_through_to_order(self) -> None:
        judge = ScriptedJudge({("r", "k"): ["pair"], "r": ["role"]})
        self.assertEqual(judge.generate(role="r", key="k"), "pair")
        self.assertEqual(judge.generate(role="r", key="k"), "role")

    def test_invalid_script_type_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            ScriptedJudge(123)  # type: ignore[arg-type]
        self.assertIn("script must be a dict or a list", str(ctx.exception))


class TestHashEmbedding(unittest.TestCase):
    def test_deterministic(self) -> None:
        emb = HashEmbedding()
        self.assertEqual(emb.embed("冷链专线"), emb.embed("冷链专线"))

    def test_default_dimension(self) -> None:
        self.assertEqual(len(HashEmbedding().embed("text")), 32)

    def test_custom_dimension(self) -> None:
        self.assertEqual(len(HashEmbedding(16).embed("text")), 16)

    def test_empty_text_is_zero_vector(self) -> None:
        emb = HashEmbedding(8)
        self.assertEqual(emb.embed(""), [0.0] * 8)

    def test_nonpositive_dim_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            HashEmbedding(0)
        self.assertIn("embedding dim must be positive", str(ctx.exception))

    def test_embed_query_same_as_embed(self) -> None:
        emb = HashEmbedding()
        self.assertEqual(emb.embed_query("x"), emb.embed("x"))

    def test_embed_documents(self) -> None:
        emb = HashEmbedding()
        docs = emb.embed_documents(["a", "b c"])
        self.assertEqual(len(docs), 2)
        self.assertEqual(len(docs[0]), 32)

    def test_async_aliases(self) -> None:
        emb = HashEmbedding()
        self.assertEqual(emb.aembed_query("x"), emb.embed_query("x"))
        self.assertEqual(emb.aembed_documents(["x"]), emb.embed_documents(["x"]))


class TestCosine(unittest.TestCase):
    def test_identical_vector_one(self) -> None:
        v = [1.0, 2.0, 3.0]
        self.assertAlmostEqual(cosine(v, v), 1.0, places=6)

    def test_zero_vector_is_zero(self) -> None:
        self.assertEqual(cosine([0.0, 0.0], [1.0, 1.0]), 0.0)
        self.assertEqual(cosine([0.0, 0.0], [0.0, 0.0]), 0.0)

    def test_dimension_mismatch_raises(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            cosine([1.0, 2.0], [1.0, 2.0, 3.0])
        self.assertIn("dimension mismatch", str(ctx.exception))

    def test_unrelated_below_one(self) -> None:
        emb = HashEmbedding(32)
        score = cosine(emb.embed("星舟物流冷链专线"), emb.embed("完全不相关的另一组词"))
        self.assertLess(score, 1.0)
        self.assertGreaterEqual(score, 0.0)


if __name__ == "__main__":
    unittest.main()
