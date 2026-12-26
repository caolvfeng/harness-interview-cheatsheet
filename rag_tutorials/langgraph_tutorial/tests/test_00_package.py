# -*- coding: utf-8 -*-
"""__init__.py：版本号与顶层导出符号完整性。"""
import unittest

import mini_langgraph as m


class PackageExportTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(m.__version__, "0.1.0")

    def test_core_exports_exist(self):
        for symbol in [
            "StateGraph", "CompiledStateGraph", "GraphView", "START", "END",
            "Send", "Command", "Interrupt", "interrupt", "StateSnapshot", "PregelTask",
            "RetryPolicy", "InMemorySaver", "CheckpointTuple", "InMemoryStore", "SearchItem",
            "ToolNode", "tools_condition", "create_react_agent",
            "Tool", "tool", "tool_to_openai_schema", "normalize_tools",
            "Runtime", "get_stream_writer", "get_config", "get_store",
        ]:
            self.assertTrue(hasattr(m, symbol), symbol)

    def test_message_exports_exist(self):
        for symbol in [
            "HumanMessage", "AIMessage", "ToolMessage", "SystemMessage",
            "RemoveMessage", "MessagesState", "add_messages",
            "convert_to_message", "message_to_dict", "messages_to_dicts",
        ]:
            self.assertTrue(hasattr(m, symbol), symbol)

    def test_channel_exports_exist(self):
        for symbol in [
            "MISSING", "LastValue", "BinaryOperatorAggregate", "Topic",
            "EphemeralValue", "AnyValue", "BaseChannel",
        ]:
            self.assertTrue(hasattr(m, symbol), symbol)

    def test_error_exports_exist(self):
        for symbol in [
            "LangGraphError", "GraphRecursionError", "InvalidUpdateError",
            "EmptyChannelError", "EmptyInputError", "GraphValueError", "GraphInterrupt",
        ]:
            self.assertTrue(hasattr(m, symbol), symbol)

    def test_all_contains_core(self):
        self.assertIn("StateGraph", m.__all__)
        self.assertIn("create_react_agent", m.__all__)


if __name__ == "__main__":
    unittest.main()
