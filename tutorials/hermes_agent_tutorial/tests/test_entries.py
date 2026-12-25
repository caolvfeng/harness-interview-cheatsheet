"""tests/test_entries.py —— 五种入口（库/CLI/Gateway/Batch/ACP）与 JSON-RPC 线路。"""
from __future__ import annotations

import io
import json
import unittest

from mini_hermes.entries import ACPServer, run_acp, run_batch, run_cli, run_gateway, run_library
from tests._helpers import mk_home, make_agent, cleanup_home


def _factory(home, replies=None):
    return lambda **kw: make_agent(home, replies or ["默认答复"])


class TestLibraryEntry(unittest.TestCase):
    def test_run_library(self):
        home = mk_home()
        res = run_library(_factory(home), "记录 BOM 成本")
        self.assertEqual(res.entry, "library")
        self.assertEqual(res.final_text, "默认答复")
        self.assertEqual(res.history_len, 2)
        self.assertIn("step", [e["type"] for e in res.events])
        cleanup_home(home)

    def test_signature(self):
        home = mk_home()
        res = run_library(_factory(home), "q")
        sig = res.signature()
        self.assertTrue(sig.startswith("library: session="))
        self.assertIn("msgs=2", sig)
        cleanup_home(home)


class TestCliEntry(unittest.TestCase):
    def test_multi_turn_same_agent(self):
        home = mk_home()
        res = run_cli(_factory(home, ["答一", "答二"]), ["第一句", "第二句"])
        self.assertEqual(res.entry, "cli")
        self.assertEqual(res.outputs, ["答一", "答二"])
        self.assertEqual(res.history_len, 4)  # 2 user + 2 assistant
        cleanup_home(home)

    def test_exit_command_stops(self):
        home = mk_home()
        res = run_cli(_factory(home, ["答一"]), ["第一句", "/exit", "第三句"])
        self.assertEqual(res.outputs, ["答一", "(exit)"])
        cleanup_home(home)

    def test_blank_lines_skipped(self):
        home = mk_home()
        res = run_cli(_factory(home, ["答一"]), ["", "  ", "第一句"])
        self.assertEqual(res.outputs, ["答一"])
        cleanup_home(home)


class TestGatewayEntry(unittest.TestCase):
    def test_run_gateway(self):
        home = mk_home()
        res = run_gateway(_factory(home), platform="telegram", chat_id="c1", user_id="u1",
                          text="你好", home=home)
        self.assertEqual(res.entry, "gateway")
        self.assertEqual(res.status if hasattr(res, "status") else res.extra["status"], "reply")
        self.assertEqual(res.final_text, "默认答复")
        cleanup_home(home)


class TestBatchEntry(unittest.TestCase):
    def test_each_task_fresh_session(self):
        home = mk_home()
        results = run_batch(_factory(home), ["任务A", "任务B", "任务C"])
        self.assertEqual(len(results), 3)
        sessions = {r.session_id for r in results}
        self.assertEqual(len(sessions), 3, "每条任务一个全新会话")
        self.assertEqual(results[0].extra["task_index"], 0)
        cleanup_home(home)


class TestACPEntry(unittest.TestCase):
    def test_run_acp_roundtrip(self):
        home = mk_home()
        res = run_acp(_factory(home), "记录成本")
        self.assertEqual(res.entry, "acp")
        self.assertEqual(res.final_text, "默认答复")
        self.assertEqual(res.extra["methods"], ["initialize", "session/new", "session/prompt"])
        self.assertGreaterEqual(res.extra["stdio_lines"], 3)
        cleanup_home(home)

    def test_unknown_method(self):
        server = ACPServer(_factory(mk_home()))
        out = server.handle({"jsonrpc": "2.0", "id": 1, "method": "nope"})
        self.assertEqual(out["error"]["code"], -32601)

    def test_unknown_session(self):
        server = ACPServer(_factory(mk_home()))
        out = server.handle({"jsonrpc": "2.0", "id": 1, "method": "session/prompt",
                             "params": {"sessionId": "missing", "prompt": [{"type": "text", "text": "x"}]}})
        self.assertEqual(out["error"]["code"], -32602)

    def test_session_cancel(self):
        server = ACPServer(_factory(mk_home()))
        out = server.handle({"jsonrpc": "2.0", "id": 1, "method": "session/cancel"})
        self.assertTrue(out["result"]["cancelled"])

    def test_serve_parse_error(self):
        server = ACPServer(_factory(mk_home()))
        inbuf = io.StringIO("not-json\n{\"jsonrpc\": \"2.0\", \"id\": 2, \"method\": \"session/cancel\"}\n")
        outbuf = io.StringIO()
        count = server.serve(inbuf, outbuf)
        # 解析失败的行不计入处理计数（见 serve 实现），成功响应一条
        self.assertEqual(count, 1)
        lines = outbuf.getvalue().splitlines()
        self.assertEqual(json.loads(lines[0])["error"]["code"], -32700)
        self.assertTrue(json.loads(lines[1])["result"]["cancelled"])

    def test_initialize_capabilities(self):
        server = ACPServer(_factory(mk_home()))
        out = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(out["result"]["agentInfo"]["name"], "mini_hermes")
        self.assertFalse(out["result"]["agentCapabilities"]["promptCapabilities"]["image"])


if __name__ == "__main__":
    unittest.main()
