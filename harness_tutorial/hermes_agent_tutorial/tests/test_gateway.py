"""tests/test_gateway.py —— 授权、配对、会话键、斜杠命令、锁、回传与钩子。"""
from __future__ import annotations

import threading
import unittest

from mini_hermes.config import HermesConfig
from mini_hermes.gateway import FakePlatform, GatewayRunner, MessageEvent
from tests._helpers import mk_home, make_agent, cleanup_home


def _runner(platforms=None, *, allowlist=None, hooks=None, mirror_to=None, agent_home=None):
    home = agent_home or mk_home()
    platforms = platforms or {"telegram": FakePlatform("telegram")}
    return GatewayRunner(
        home=home, platforms=platforms,
        make_agent=lambda **kw: make_agent(home),
        config=HermesConfig(), allowlist=allowlist or {"telegram:u1"},
        hooks=hooks, mirror_to=mirror_to,
    )


def _event(text="你好", *, chat_type="dm", user="u1", chat="c1", platform="telegram", thread=None):
    return MessageEvent(platform=platform, chat_id=chat, user_id=user, text=text,
                        chat_type=chat_type, thread_id=thread)


class TestAuthorization(unittest.TestCase):
    def test_allowlist_by_user(self):
        r = _runner(allowlist={"telegram:u1"})
        reply = r.handle(_event())
        self.assertEqual(reply.status, "reply")

    def test_allowlist_by_chat(self):
        r = _runner(allowlist={"telegram:c1"})
        reply = r.handle(_event(user="stranger"))
        self.assertEqual(reply.status, "reply")

    def test_dm_pairing_flow(self):
        r = _runner()
        reply = r.handle(_event(user="stranger"))
        self.assertEqual(reply.status, "pairing")
        self.assertIn("配对码", reply.reply)
        # 用配对码确认后放行
        code = r.pending_pairing[("telegram", "stranger")]
        self.assertEqual(r.pair(code), ("telegram", "stranger"))
        reply2 = r.handle(_event(user="stranger"))
        self.assertEqual(reply2.status, "reply")

    def test_group_unauthorized_denied(self):
        r = _runner()
        reply = r.handle(_event(chat_type="group", user="stranger"))
        self.assertEqual(reply.status, "denied")
        self.assertEqual(r.stats["denied"], 1)

    def test_unknown_platform(self):
        r = _runner(platforms={})
        reply = r.handle(_event(platform="wechat"))
        self.assertEqual(reply.status, "error")


class TestSessionKey(unittest.TestCase):
    def test_key_contains_platform_chat(self):
        ev = _event(chat="c9", thread=None)
        key = GatewayRunner.session_key(ev, "main")
        self.assertEqual(key, "agent:main:telegram:dm:c9")

    def test_thread_id_appended(self):
        ev = _event(thread="t1")
        key = GatewayRunner.session_key(ev, "main")
        self.assertTrue(key.endswith(":thread:t1"))


class TestHooks(unittest.TestCase):
    def test_drop_hook(self):
        def hook(ev):
            return {"action": "drop", "by": "guard"}

        r = _runner(hooks=[hook])
        reply = r.handle(_event())
        self.assertEqual(reply.status, "hooked")
        self.assertEqual(r.stats["hooked"], 1)

    def test_rewrite_hook(self):
        def hook(ev):
            return {"action": "rewrite", "text": "改写后的消息"}

        r = _runner(hooks=[hook])
        reply = r.handle(_event("原始"))
        self.assertEqual(reply.status, "reply")
        agent = next(iter(r.agents.values()))
        self.assertIn("改写后的消息", agent.messages[0]["content"])


class TestCommands(unittest.TestCase):
    def test_new_command(self):
        r = _runner()
        r.handle(_event("先聊一句"))
        reply = r.handle(_event("/new"))
        self.assertEqual(reply.status, "command")
        self.assertNotIn("c1", r.agents)

    def test_status_command(self):
        r = _runner()
        r.handle(_event("hi"))
        reply = r.handle(_event("/status"))
        self.assertEqual(reply.status, "command")
        self.assertIn("messages=", reply.reply)

    def test_help_command(self):
        r = _runner()
        reply = r.handle(_event("/help"))
        self.assertIn("/new", reply.reply)

    def test_unknown_command_passthrough(self):
        r = _runner()
        # 未知命令返回 None，进入正常模型循环
        reply = r.handle(_event("/bogus"))
        self.assertEqual(reply.status, "reply")


class TestLockAndMirror(unittest.TestCase):
    def test_busy_when_locked(self):
        r = _runner()
        ev = _event()
        key = GatewayRunner.session_key(ev)
        lock = r.locks.setdefault(key, threading.Lock())
        lock.acquire()
        try:
            reply = r.handle(ev)
            self.assertEqual(reply.status, "busy")
            self.assertEqual(r.stats["busy"], 1)
        finally:
            lock.release()

    def test_mirror_to_other_platform(self):
        other = FakePlatform("other")
        r = _runner(platforms={"telegram": FakePlatform("telegram"), "other": other},
                    mirror_to=["other"])
        r.handle(_event("正文"))
        self.assertEqual(len(other.outbox), 1)
        self.assertIn("mirrored", other.outbox[0]["text"])

    def test_stats_counters(self):
        home = mk_home()
        adapter = FakePlatform("telegram")
        r = GatewayRunner(home=home, platforms={"telegram": adapter},
                          make_agent=lambda **kw: make_agent(home, ["答一", "答二"]),
                          config=HermesConfig(), allowlist={"telegram:u1"})
        r.handle(_event("a"))
        r.handle(_event("b"))
        self.assertEqual(r.stats["received"], 2)
        self.assertEqual(r.stats["replied"], 2)

    def test_reply_goes_to_adapter(self):
        adapter = FakePlatform("telegram")
        r = GatewayRunner(home=mk_home(), platforms={"telegram": adapter},
                          make_agent=lambda **kw: make_agent(mk_home()), config=HermesConfig(),
                          allowlist={"telegram:u1"})
        r.handle(_event("hi"))
        self.assertEqual(adapter.outbox[-1]["chat_id"], "c1")


if __name__ == "__main__":
    unittest.main()
