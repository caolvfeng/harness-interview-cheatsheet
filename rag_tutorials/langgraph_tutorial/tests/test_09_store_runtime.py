# -*- coding: utf-8 -*-
"""InMemoryStore 键值/检索/过滤，以及图内 Runtime 上下文。"""
import unittest
from typing import TypedDict

from mini_langgraph import (
    END,
    START,
    InMemoryStore,
    Runtime,
    StateGraph,
    get_config,
    get_store,
    get_stream_writer,
)


class StoreBasicTests(unittest.TestCase):
    def setUp(self):
        self.store = InMemoryStore()

    def test_put_get_roundtrip(self):
        self.store.put(("n",), "k1", {"v": 1})
        item = self.store.get(("n",), "k1")
        self.assertEqual(item.value, {"v": 1})
        self.assertEqual(item.key, "k1")
        self.assertEqual(item.namespace, ("n",))

    def test_get_missing_returns_none(self):
        self.assertIsNone(self.store.get(("n",), "nope"))

    def test_delete(self):
        self.store.put(("n",), "k1", {"v": 1})
        self.store.delete(("n",), "k1")
        self.assertIsNone(self.store.get(("n",), "k1"))

    def test_delete_missing_is_noop(self):
        self.store.delete(("n",), "nope")

    def test_namespace_tuple(self):
        self.store.put(("a", "b"), "k1", {"v": 1})
        self.assertEqual(self.store.get(("a", "b"), "k1").namespace, ("a", "b"))

    def test_namespace_string_dotted(self):
        self.store.put("a.b", "k1", {"v": 1})
        self.assertEqual(self.store.get(("a", "b"), "k1").namespace, ("a", "b"))

    def test_put_non_dict_value_raises(self):
        with self.assertRaises(TypeError):
            self.store.put(("n",), "k1", "not-a-dict")

    def test_empty_namespace_raises(self):
        with self.assertRaises(ValueError):
            self.store.put("", "k1", {"v": 1})


class StoreSearchTests(unittest.TestCase):
    def setUp(self):
        self.store = InMemoryStore()
        self.store.put(("a", "b"), "k1", {"v": 1, "tag": "apple"})
        self.store.put(("a", "c"), "k2", {"v": 2, "tag": "banana"})
        self.store.put(("a", "d"), "k3", {"v": 3, "tag": "grape"})

    def test_search_prefix(self):
        items = self.store.search(("a",))
        self.assertEqual([i.key for i in items], ["k1", "k2", "k3"])

    def test_search_nested_prefix(self):
        items = self.store.search(("a", "c"))
        self.assertEqual([i.key for i in items], ["k2"])

    def test_search_query_keyword(self):
        items = self.store.search(("a",), query="apple")
        self.assertEqual([i.key for i in items], ["k1"])

    def test_filter_eq(self):
        items = self.store.search(("a",), filter={"v": {"$eq": 1}})
        self.assertEqual([i.key for i in items], ["k1"])

    def test_filter_ne(self):
        items = self.store.search(("a",), filter={"v": {"$ne": 1}})
        self.assertEqual([i.key for i in items], ["k2", "k3"])

    def test_filter_gt(self):
        items = self.store.search(("a",), filter={"v": {"$gt": 1}})
        self.assertEqual([i.key for i in items], ["k2", "k3"])

    def test_filter_gte(self):
        items = self.store.search(("a",), filter={"v": {"$gte": 2}})
        self.assertEqual([i.key for i in items], ["k2", "k3"])

    def test_filter_lt(self):
        items = self.store.search(("a",), filter={"v": {"$lt": 3}})
        self.assertEqual([i.key for i in items], ["k1", "k2"])

    def test_filter_lte(self):
        items = self.store.search(("a",), filter={"v": {"$lte": 2}})
        self.assertEqual([i.key for i in items], ["k1", "k2"])

    def test_limit(self):
        items = self.store.search(("a",), limit=1)
        self.assertEqual(len(items), 1)

    def test_list_namespaces(self):
        ns = self.store.list_namespaces()
        self.assertEqual(ns, [("a", "b"), ("a", "c"), ("a", "d")])

    def test_list_namespaces_prefix(self):
        ns = self.store.list_namespaces(prefix=("a", "c"))
        self.assertEqual(ns, [("a", "c")])

    def test_search_item_fields(self):
        item = self.store.get(("a", "b"), "k1")
        self.assertIsNotNone(item.created_at)
        self.assertIsNotNone(item.updated_at)
        self.assertIsNone(item.score)
        self.assertEqual(item["value"], {"v": 1, "tag": "apple"})


class GraphRuntimeTests(unittest.TestCase):
    def test_node_writes_via_runtime_store(self):
        store = InMemoryStore()
        g = StateGraph(_State)

        def node(state, runtime):
            runtime.store.put(("r",), "k", {"echo": state["q"]})
            return {}

        g.add_node("node", node)
        g.add_edge(START, "node")
        g.add_edge("node", END)
        g.compile(store=store).invoke({"q": "hello"})
        self.assertEqual(store.get(("r",), "k").value, {"echo": "hello"})

    def test_get_store_in_node(self):
        store = InMemoryStore()
        g = StateGraph(_State)

        def node(state):
            get_store().put(("g",), "k", {"echo": state["q"]})
            return {}

        g.add_node("node", node)
        g.add_edge(START, "node")
        g.add_edge("node", END)
        g.compile(store=store).invoke({"q": "hi"})
        self.assertEqual(store.get(("g",), "k").value, {"echo": "hi"})

    def test_get_config_in_node(self):
        captured = {}
        g = StateGraph(_State)

        def node(state, config):
            captured["config"] = config
            return {}

        g.add_node("node", node)
        g.add_edge(START, "node")
        g.add_edge("node", END)
        g.compile().invoke({"q": "hi"}, {"recursion_limit": 7})
        self.assertEqual(captured["config"]["recursion_limit"], 7)

    def test_get_stream_writer_in_node(self):
        g = StateGraph(_State)

        def node(state):
            get_stream_writer()({"evt": 1})
            return {}

        g.add_node("node", node)
        g.add_edge(START, "node")
        g.add_edge("node", END)
        events = list(g.compile().stream({"q": "hi"}, stream_mode="custom"))
        self.assertEqual(events, [{"evt": 1}])

    def test_runtime_dataclass_fields(self):
        store = InMemoryStore()
        rt = Runtime(context={"c": 1}, store=store, config={"a": 1}, task_id="t-1")
        self.assertEqual(rt.context, {"c": 1})
        self.assertIs(rt.store, store)
        self.assertEqual(rt.config, {"a": 1})
        self.assertEqual(rt.task_id, "t-1")
        self.assertEqual(rt._execution_info, {"task_id": "t-1"})

    def test_runtime_default_stream_writer_is_noop(self):
        rt = Runtime()
        rt.stream_writer({"anything": 1})  # no-op 不报错


class _State(TypedDict):
    q: str


if __name__ == "__main__":
    unittest.main()
