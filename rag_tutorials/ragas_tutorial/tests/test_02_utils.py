# -*- coding: utf-8 -*-
"""test_02_utils.py —— utils.py：分词、实体集、切句、聚合、F1、哈希与命名转换。"""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mini_ragas.utils import (  # noqa: E402
    camel_to_snake,
    clamp,
    entity_set,
    f1_score,
    is_nan,
    mean,
    round6,
    split_claims,
    split_sentences,
    stable_hash,
    token_overlap_ratio,
    tokenize,
)


class TestIsNan(unittest.TestCase):
    def test_only_recognizes_float_nan(self) -> None:
        self.assertTrue(is_nan(float("nan")))

    def test_non_nan_values(self) -> None:
        for value in (None, 0, "", 0.0, 1.5, "nan", [], float("inf")):
            with self.subTest(value=value):
                self.assertFalse(is_nan(value))


class TestCamelToSnake(unittest.TestCase):
    def test_pascal_case(self) -> None:
        self.assertEqual(camel_to_snake("ContextPrecision"), "context_precision")

    def test_acronym(self) -> None:
        self.assertEqual(camel_to_snake("HTTPError"), "http_error")

    def test_acronym_before_lower(self) -> None:
        self.assertEqual(camel_to_snake("ABCDef"), "abc_def")

    def test_hyphen_normalized(self) -> None:
        self.assertEqual(camel_to_snake("answer-relevancy"), "answer_relevancy")

    def test_empty(self) -> None:
        self.assertEqual(camel_to_snake(""), "")


class TestStableHash(unittest.TestCase):
    def test_deterministic(self) -> None:
        self.assertEqual(stable_hash("abc"), stable_hash("abc"))

    def test_default_length_16(self) -> None:
        self.assertEqual(len(stable_hash("abc")), 16)

    def test_custom_length(self) -> None:
        self.assertEqual(len(stable_hash("abc", 8)), 8)

    def test_different_text_different_hash(self) -> None:
        self.assertNotEqual(stable_hash("x"), stable_hash("y"))

    def test_sha256_hex_chars(self) -> None:
        self.assertTrue(all(c in "0123456789abcdef" for c in stable_hash("x")))


class TestTokenize(unittest.TestCase):
    def test_english_lowercased(self) -> None:
        self.assertEqual(tokenize("The Answer Is 42"), ["answer", "42"])

    def test_cjk_single_chars(self) -> None:
        tokens = tokenize("星舟物流")
        self.assertEqual(tokens, ["星", "舟", "物", "流"])

    def test_stopword_removed(self) -> None:
        self.assertNotIn("的", tokenize("星舟的物流"))
        self.assertNotIn("the", tokenize("the logistics"))

    def test_empty_and_none(self) -> None:
        self.assertEqual(tokenize(""), [])
        self.assertEqual(tokenize(None), [])

    def test_preserves_order(self) -> None:
        tokens = tokenize("冷链 专线 广州 深圳")
        self.assertEqual(tokens, ["冷", "链", "专", "线", "广", "州", "深", "圳"])


class TestEntitySet(unittest.TestCase):
    def test_english_requires_two_chars(self) -> None:
        self.assertEqual(entity_set("a Star"), {"star"})

    def test_cjk_chars(self) -> None:
        self.assertEqual(entity_set("冷链"), {"冷", "链"})

    def test_empty(self) -> None:
        self.assertEqual(entity_set(None), set())

    def test_stopword_excluded(self) -> None:
        self.assertNotIn("the", entity_set("the Star"))

    def test_case_normalized(self) -> None:
        self.assertEqual(entity_set("Star STAR"), {"star"})


class TestSplitSentences(unittest.TestCase):
    def test_chinese_delimiters(self) -> None:
        self.assertEqual(split_sentences("甲。乙！丙；丁"), ["甲", "乙", "丙", "丁"])

    def test_english_delimiters(self) -> None:
        self.assertEqual(split_sentences("a! b? c; d"), ["a", "b", "c", "d"])

    def test_strip_and_drop_empty(self) -> None:
        self.assertEqual(split_sentences("  a 。  。 b "), ["a", "b"])

    def test_none(self) -> None:
        self.assertEqual(split_sentences(None), [])

    def test_split_claims_delegates(self) -> None:
        self.assertEqual(split_claims("x。y"), split_sentences("x。y"))


class TestTokenOverlap(unittest.TestCase):
    def test_full_overlap(self) -> None:
        self.assertEqual(token_overlap_ratio(["a", "b"], ["b", "a"]), 1.0)

    def test_no_overlap(self) -> None:
        self.assertEqual(token_overlap_ratio(["x", "y"], ["a", "b"]), 0.0)

    def test_half_overlap(self) -> None:
        self.assertAlmostEqual(
            token_overlap_ratio(["a", "b"], ["a", "c"]), 0.5, places=6)

    def test_empty_claim_is_zero(self) -> None:
        self.assertEqual(token_overlap_ratio([], ["a"]), 0.0)


class TestMean(unittest.TestCase):
    def test_plain_mean(self) -> None:
        self.assertAlmostEqual(mean([1.0, 2.0, 3.0]), 2.0, places=6)

    def test_filters_nan(self) -> None:
        self.assertAlmostEqual(mean([1.0, float("nan"), 2.0]), 1.5, places=6)

    def test_filters_none(self) -> None:
        self.assertAlmostEqual(mean([None, 4.0]), 4.0, places=6)

    def test_empty_is_nan(self) -> None:
        self.assertTrue(math.isnan(mean([])))

    def test_all_invalid_is_nan(self) -> None:
        self.assertTrue(math.isnan(mean([None, float("nan")])))


class TestF1Score(unittest.TestCase):
    def test_perfect(self) -> None:
        self.assertEqual(f1_score(2, 0, 0), 1.0)

    def test_balanced(self) -> None:
        self.assertAlmostEqual(f1_score(1, 1, 1), 0.5, places=6)

    def test_no_tp(self) -> None:
        self.assertEqual(f1_score(0, 2, 2), 0.0)

    def test_all_zero(self) -> None:
        self.assertEqual(f1_score(0, 0, 0), 0.0)


class TestRound6(unittest.TestCase):
    def test_round_three_quarters(self) -> None:
        self.assertEqual(round6(1 / 3), 0.333333)

    def test_nan_passthrough(self) -> None:
        self.assertTrue(math.isnan(round6(float("nan"))))

    def test_none_to_nan(self) -> None:
        self.assertTrue(math.isnan(round6(None)))

    def test_integer_unchanged(self) -> None:
        self.assertEqual(round6(2), 2.0)


class TestClamp(unittest.TestCase):
    def test_clamp_low(self) -> None:
        self.assertEqual(clamp(-1), 0.0)

    def test_clamp_high(self) -> None:
        self.assertEqual(clamp(2), 1.0)

    def test_inside(self) -> None:
        self.assertEqual(clamp(0.3), 0.3)

    def test_nan_passthrough(self) -> None:
        self.assertTrue(math.isnan(clamp(float("nan"))))


if __name__ == "__main__":
    unittest.main()
