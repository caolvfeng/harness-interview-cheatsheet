# -*- coding: utf-8 -*-
"""messages.py：消息构造、add_messages reducer、convert_to_message、字典序列化、MessagesState。"""
import unittest

from mini_langgraph import (
    AIMessage,
    HumanMessage,
    MessagesState,
    RemoveMessage,
    SystemMessage,
    ToolMessage,
    add_messages,
    convert_to_message,
    convert_to_messages,
    message_to_dict,
    messages_to_dicts,
)


class MessageConstructionTests(unittest.TestCase):
    def test_human_message_type_and_content(self):
        m = HumanMessage(content="hello", id="h-1")
        self.assertEqual(m.type, "human")
        self.assertEqual(m.content, "hello")
        self.assertEqual(m.id, "h-1")

    def test_ai_message_type(self):
        m = AIMessage(content="ok")
        self.assertEqual(m.type, "ai")

    def test_tool_message_type_and_status(self):
        m = ToolMessage(content="r", tool_call_id="c1", name="fn")
        self.assertEqual(m.type, "tool")
        self.assertEqual(m.tool_call_id, "c1")
        self.assertEqual(m.status, "success")

    def test_system_message_type(self):
        m = SystemMessage(content="sys")
        self.assertEqual(m.type, "system")

    def test_ai_default_tool_calls_and_usage(self):
        m = AIMessage(content="x")
        self.assertEqual(m.tool_calls, [])
        self.assertIsNone(m.usage_metadata)

    def test_ai_accepts_tool_calls(self):
        calls = [{"name": "echo", "args": {"text": "hi"}, "id": "call-1", "type": "tool_call"}]
        m = AIMessage(content="", tool_calls=calls)
        self.assertEqual(m.tool_calls, calls)

    def test_default_id_is_32_hex(self):
        m = HumanMessage(content="x")
        self.assertEqual(len(m.id), 32)
        self.assertTrue(all(c in "0123456789abcdef" for c in m.id))

    def test_name_defaults_none(self):
        self.assertIsNone(HumanMessage(content="x").name)


class AddMessagesTests(unittest.TestCase):
    def test_append(self):
        left = [HumanMessage(content="a", id="1")]
        right = [HumanMessage(content="b", id="2")]
        out = add_messages(left, right)
        self.assertEqual([x.content for x in out], ["a", "b"])

    def test_replace_same_id(self):
        left = [HumanMessage(content="old", id="1")]
        right = [HumanMessage(content="new", id="1")]
        out = add_messages(left, right)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].content, "new")

    def test_remove_message_by_id(self):
        left = [HumanMessage(content="a", id="1"), HumanMessage(content="b", id="2")]
        right = [RemoveMessage(id="1")]
        out = add_messages(left, right)
        self.assertEqual([x.id for x in out], ["2"])

    def test_two_arg_returns_new_list(self):
        left = [HumanMessage(content="a", id="1")]
        out = add_messages(left, [])
        self.assertEqual(out, left)
        self.assertIsNot(out, left)

    def test_single_arg_returns_list_copy(self):
        left = [HumanMessage(content="a", id="1")]
        out = add_messages(left)
        self.assertEqual(out, left)
        self.assertIsNot(out, left)

    def test_no_args_returns_reducer_closure(self):
        reducer = add_messages()
        self.assertTrue(callable(reducer))
        out = reducer([HumanMessage(content="a", id="1")], [HumanMessage(content="b", id="2")])
        self.assertEqual([x.content for x in out], ["a", "b"])

    def test_right_single_non_list_wrapped(self):
        m = AIMessage(content="b", id="2")
        out = add_messages([HumanMessage(content="a", id="1")], m)
        self.assertEqual(len(out), 2)

    def test_right_tuple_accepted(self):
        out = add_messages([HumanMessage(content="a", id="1")],
                           (HumanMessage(content="b", id="2"),))
        self.assertEqual([x.content for x in out], ["a", "b"])

    def test_convert_to_messages_iterable(self):
        msgs = convert_to_messages([
            {"role": "human", "content": "a"},
            {"role": "ai", "content": "b"},
        ])
        self.assertEqual([type(x).__name__ for x in msgs], ["HumanMessage", "AIMessage"])


class ConvertToMessageTests(unittest.TestCase):
    def test_message_passed_through(self):
        m = HumanMessage(content="x")
        self.assertIs(convert_to_message(m), m)

    def test_remove_message_passed_through(self):
        r = RemoveMessage(id="1")
        self.assertIs(convert_to_message(r), r)

    def test_dict_human(self):
        m = convert_to_message({"role": "human", "content": "hi"})
        self.assertIsInstance(m, HumanMessage)

    def test_dict_user_alias(self):
        m = convert_to_message({"role": "user", "content": "hi"})
        self.assertIsInstance(m, HumanMessage)

    def test_dict_assistant(self):
        m = convert_to_message({"role": "assistant", "content": "hi"})
        self.assertIsInstance(m, AIMessage)

    def test_dict_type_human(self):
        m = convert_to_message({"type": "human", "content": "hi"})
        self.assertIsInstance(m, HumanMessage)

    def test_dict_tool_mapping(self):
        m = convert_to_message({"role": "tool", "content": "t", "tool_call_id": "c9"})
        self.assertIsInstance(m, ToolMessage)
        self.assertEqual(m.tool_call_id, "c9")

    def test_dict_system(self):
        m = convert_to_message({"role": "system", "content": "s"})
        self.assertIsInstance(m, SystemMessage)

    def test_dict_remove(self):
        m = convert_to_message({"role": "remove", "id": "1"})
        self.assertIsInstance(m, RemoveMessage)

    def test_str_raises(self):
        with self.assertRaises(ValueError):
            convert_to_message("not a message")

    def test_unknown_role_raises(self):
        with self.assertRaises(ValueError):
            convert_to_message({"role": "wizard", "content": "x"})


class SerializationTests(unittest.TestCase):
    def test_human_to_dict_role(self):
        d = message_to_dict(HumanMessage(content="hi", id="1"))
        self.assertEqual(d["role"], "user")
        self.assertEqual(d["content"], "hi")

    def test_ai_to_dict_assistant(self):
        d = message_to_dict(AIMessage(content="yo", tool_calls=[{"name": "f", "args": {}}]))
        self.assertEqual(d["role"], "assistant")
        self.assertIn("tool_calls", d)

    def test_tool_to_dict(self):
        d = message_to_dict(ToolMessage(content="t", tool_call_id="c1", name="fn"))
        self.assertEqual(d["role"], "tool")
        self.assertEqual(d["tool_call_id"], "c1")
        self.assertEqual(d["name"], "fn")

    def test_name_omitted_when_none(self):
        d = message_to_dict(HumanMessage(content="hi"))
        self.assertNotIn("name", d)

    def test_messages_to_dicts(self):
        msgs = [HumanMessage(content="a"), AIMessage(content="b")]
        out = messages_to_dicts(msgs)
        self.assertEqual([x["role"] for x in out], ["user", "assistant"])

    def test_dict_passed_through(self):
        d = {"role": "user", "content": "x"}
        self.assertIs(message_to_dict(d), d)

    def test_system_to_dict(self):
        d = message_to_dict(SystemMessage(content="sys"))
        self.assertEqual(d["role"], "system")
        self.assertEqual(d["content"], "sys")


class MessagesStateTests(unittest.TestCase):
    def test_state_declares_messages(self):
        hints = getattr(MessagesState, "__annotations__", {})
        self.assertIn("messages", hints)

    def test_state_messages_resolves_to_aggregate(self):
        from mini_langgraph import BinaryOperatorAggregate, channels_from_schema
        factories = channels_from_schema(MessagesState)
        self.assertIsInstance(factories["messages"](), BinaryOperatorAggregate)


if __name__ == "__main__":
    unittest.main()
