# -*- coding: utf-8 -*-
"""channels.py：LastValue / BinaryOperatorAggregate / Topic / EphemeralValue / AnyValue / channels_from_schema。"""
import operator
import unittest
from typing import Annotated, TypedDict

from mini_langgraph import (
    MISSING,
    AnyValue,
    BaseChannel,
    BinaryOperatorAggregate,
    EmptyChannelError,
    EphemeralValue,
    InvalidUpdateError,
    LastValue,
    Topic,
    channels_from_schema,
)


def _concat(a, b):
    return list(a) + list(b)


class LastValueTests(unittest.TestCase):
    def test_lastvalue_stores_last_write(self):
        ch = LastValue()
        ch.key = "x"
        self.assertTrue(ch.update(["a"]))
        self.assertEqual(ch.get(), "a")
        self.assertEqual(ch.version, 1)

    def test_lastvalue_overwrites_within_step(self):
        ch = LastValue()
        ch.key = "x"
        ch.update(["first"])
        ch.update(["second"])
        self.assertEqual(ch.get(), "second")

    def test_lastvalue_multiple_values_raises(self):
        ch = LastValue()
        ch.key = "x"
        with self.assertRaises(InvalidUpdateError) as ctx:
            ch.update(["v1", "v2"])
        self.assertEqual(
            str(ctx.exception),
            "At key 'x': Can receive only one value per step. "
            "Use an Annotated key to handle multiple values.",
        )

    def test_lastvalue_empty_values_no_change(self):
        ch = LastValue()
        ch.key = "x"
        self.assertFalse(ch.update([]))
        self.assertFalse(ch.is_set())


class BinaryOperatorAggregateTests(unittest.TestCase):
    def test_add_folds_values(self):
        ch = BinaryOperatorAggregate(int, operator.add)
        ch.key = "n"
        ch.update([1, 2, 3])
        self.assertEqual(ch.get(), 6)

    def test_custom_reducer(self):
        ch = BinaryOperatorAggregate(list, _concat)
        ch.key = "items"
        ch.update([[1], [2, 3]])
        self.assertEqual(ch.get(), [1, 2, 3])

    def test_first_value_direct_no_reducer_call(self):
        # 首次写入直接取新值，不对空值调用 reducer；用一个会炸的 reducer 验证
        def boom(a, b):
            raise AssertionError("reducer should not be called on first value")
        ch = BinaryOperatorAggregate(object, boom)
        ch.key = "x"
        ch.update([{"v": 1}])
        self.assertEqual(ch.get(), {"v": 1})

    def test_second_value_invokes_reducer(self):
        calls = []
        def reducer(a, b):
            calls.append((a, b))
            return a + b
        ch = BinaryOperatorAggregate(int, reducer)
        ch.update([1])
        ch.update([2])
        self.assertEqual(calls, [(1, 2)])
        self.assertEqual(ch.get(), 3)

    def test_requires_operator(self):
        with self.assertRaises(ValueError):
            BinaryOperatorAggregate(int)

    def test_empty_values_no_change(self):
        ch = BinaryOperatorAggregate(int, operator.add)
        self.assertFalse(ch.update([]))


class TopicTests(unittest.TestCase):
    def test_topic_accumulates(self):
        ch = Topic()
        ch.key = "log"
        ch.update(["a"])
        ch.update(["b", "c"])
        self.assertEqual(ch.get(), ["a", "b", "c"])

    def test_topic_accumulate_flag(self):
        ch = Topic(accumulate=False)
        ch.key = "log"
        ch.update(["a"])
        ch.update(["b"])
        self.assertEqual(ch.get(), ["b"])

    def test_topic_version_increases(self):
        ch = Topic()
        ch.update(["x"])
        ch.update(["y"])
        self.assertEqual(ch.version, 2)


class EphemeralValueTests(unittest.TestCase):
    def test_ephemeral_update_and_read(self):
        ch = EphemeralValue()
        ch.key = "tmp"
        ch.update([7])
        self.assertEqual(ch.get(), 7)

    def test_ephemeral_clear_after_step(self):
        ch = EphemeralValue()
        ch.update([7])
        ch.clear_ephemeral()
        self.assertFalse(ch.is_set())
        with self.assertRaises(EmptyChannelError):
            ch.get()

    def test_ephemeral_multiple_raises(self):
        ch = EphemeralValue()
        ch.key = "tmp"
        with self.assertRaises(InvalidUpdateError):
            ch.update(["a", "b"])


class AnyValueTests(unittest.TestCase):
    def test_anyvalue_last_write_no_single_write_protection(self):
        ch = AnyValue()
        ch.key = "x"
        ch.update(["a", "b"])
        self.assertEqual(ch.get(), "b")

    def test_anyvalue_version(self):
        ch = AnyValue()
        ch.update(["a"])
        ch.update(["b"])
        self.assertEqual(ch.version, 2)


class BaseChannelTests(unittest.TestCase):
    def test_empty_channel_get_raises(self):
        ch = BaseChannel()
        ch.key = "missing"
        with self.assertRaises(EmptyChannelError) as ctx:
            ch.get()
        self.assertIn("'missing'", str(ctx.exception))

    def test_missing_means_unset(self):
        ch = BaseChannel()
        self.assertIs(MISSING, ch.value)
        self.assertFalse(ch.is_set())

    def test_checkpoint_roundtrip(self):
        ch = LastValue()
        ch.key = "x"
        ch.update([{"a": 1}])
        cp = ch.checkpoint()
        cp["a"] = 999  # 快照必须是深拷贝，回写不影响通道
        self.assertEqual(ch.get(), {"a": 1})
        ch2 = LastValue()
        ch2.from_checkpoint(cp)
        self.assertEqual(ch2.get(), {"a": 999})


class _Schema(TypedDict):
    plain: int
    counted: Annotated[list, operator.add]


class ChannelsFromSchemaTests(unittest.TestCase):
    def test_plain_key_maps_to_lastvalue(self):
        factories = channels_from_schema(_Schema)
        self.assertIn("plain", factories)
        self.assertIn("counted", factories)
        self.assertIsInstance(factories["plain"](), LastValue)

    def test_annotated_reducer_maps_to_binary_operator(self):
        factories = channels_from_schema(_Schema)
        ch = factories["counted"]()
        self.assertIsInstance(ch, BinaryOperatorAggregate)
        ch.update([1, 2])
        self.assertEqual(ch.get(), 3)

    def test_annotation_without_callable_extras_falls_back_to_lastvalue(self):
        class _S(TypedDict):
            x: Annotated[int, "metadata"]
        factories = channels_from_schema(_S)
        self.assertIsInstance(factories["x"](), LastValue)


if __name__ == "__main__":
    unittest.main()
