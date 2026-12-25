"""mini_hermes.gateway —— Gateway 常驻消息平台层：授权、配对、会话键、斜杠命令、锁与回传。

真实源码：gateway/run.py（GatewayRunner、_handle_message、_handle_message_with_agent）、
gateway/run_inbound.py、gateway/authz_mixin.py（dm_policy: open/allowlist/disabled/pairing）、
gateway/platforms/event.py（MessageEvent）、gateway/platforms/base.py、gateway/hooks.py。
讲义第 2、25 章逐段讲。
"""
from __future__ import annotations

import secrets
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class MessageEvent:
    platform: str
    chat_id: str
    user_id: str
    text: str
    chat_type: str = "dm"        # dm | group
    thread_id: str | None = None
    message_id: str = ""


class PlatformAdapter(ABC):
    name: str = "base"

    def __init__(self) -> None:
        self.outbox: list[dict[str, str]] = []

    @abstractmethod
    def send(self, chat_id: str, text: str) -> None: ...


class FakePlatform(PlatformAdapter):
    """记录型适配器：真实工程里 25+ 平台都继承同一个 base（收消息 → MessageEvent，发消息 → send）。"""

    def __init__(self, name: str):
        super().__init__()
        self.name = name

    def send(self, chat_id: str, text: str) -> None:
        self.outbox.append({"platform": self.name, "chat_id": chat_id, "text": text})


@dataclass
class GatewayReply:
    status: str                  # reply | command | pairing | denied | busy | hooked | error
    session_key: str = ""
    reply: str = ""
    session_id: str = ""
    detail: dict[str, Any] = field(default_factory=dict)


class GatewayRunner:
    """一条消息的旅程：授权 → 会话键 → 加锁 → 取/建 AIAgent（带该会话历史）→ 跑一轮 → 适配器回传。"""

    def __init__(self, home, *, platforms: dict[str, PlatformAdapter], make_agent: Callable[..., Any],
                 config: Any, session_store: Any = None, allowlist: set[str] | None = None,
                 hooks: list[Callable[[MessageEvent], Any]] | None = None, mirror_to: list[str] | None = None):
        self.home = home
        self.platforms = platforms
        self.make_agent = make_agent
        self.config = config
        self.store = session_store
        self.allowlist = set(allowlist or set())      # "platform:user_id"
        self.hooks = list(hooks or [])
        self.mirror_to = list(mirror_to or [])
        self.paired: dict[str, set[str]] = {}         # platform -> approved user_ids
        self.pending_pairing: dict[tuple[str, str], str] = {}  # (platform,user) -> code
        self.agents: dict[str, Any] = {}
        self.session_ids: dict[str, str] = {}
        self.locks: dict[str, threading.Lock] = {}
        self.stats = {"received": 0, "replied": 0, "denied": 0, "pairing": 0, "busy": 0, "hooked": 0, "commands": 0}

    # ── 授权 ─────────────────────────────────────────────────────────────
    def _is_authorized(self, ev: MessageEvent) -> bool:
        if f"{ev.platform}:{ev.chat_id}" in self.allowlist or f"{ev.platform}:{ev.user_id}" in self.allowlist:
            return True
        return ev.user_id in self.paired.get(ev.platform, set())

    def pair(self, code: str) -> tuple[str, str] | None:
        """`hermes pair <code>`：终端侧确认配对码，把该用户加入白名单。"""
        for key, pending in list(self.pending_pairing.items()):
            if pending == code:
                self.pending_pairing.pop(key, None)
                self.paired.setdefault(key[0], set()).add(key[1])
                return key
        return None

    @staticmethod
    def session_key(ev: MessageEvent, profile: str = "main") -> str:
        key = f"agent:{profile}:{ev.platform}:{ev.chat_type}:{ev.chat_id}"
        if ev.thread_id:
            key += f":thread:{ev.thread_id}"
        return key

    # ── 主入口 ───────────────────────────────────────────────────────────
    def handle(self, ev: MessageEvent) -> GatewayReply:
        self.stats["received"] += 1
        adapter = self.platforms.get(ev.platform)
        if adapter is None:
            return GatewayReply("error", reply=f"未知平台 {ev.platform}")

        # 1) pre_gateway_message hooks：可静默丢弃或改写文本
        for hook in self.hooks:
            verdict = hook(ev)
            if verdict and verdict.get("action") == "drop":
                self.stats["hooked"] += 1
                return GatewayReply("hooked", detail={"by": verdict.get("by", "hook")})
            if verdict and verdict.get("action") == "rewrite":
                ev.text = verdict.get("text", ev.text)

        # 2) 授权：白名单/已配对放行；陌生 DM 走配对握手；陌生群聊直接拒绝
        if not self._is_authorized(ev):
            if ev.chat_type == "dm":
                key = (ev.platform, ev.user_id)
                code = self.pending_pairing.get(key)
                if code is None:
                    code = secrets.token_hex(3).upper()
                    self.pending_pairing[key] = code
                self.stats["pairing"] += 1
                text = f"你是新用户，尚未配对。配对码：{code}（在终端执行 hermes pair {code}）"
                adapter.send(ev.chat_id, text)
                return GatewayReply("pairing", reply=text, detail={"code": code})
            self.stats["denied"] += 1
            return GatewayReply("denied", reply="该群未授权，消息已忽略")

        key = self.session_key(ev, getattr(self.config, "profile", "main"))

        # 3) 斜杠命令：不进入模型循环
        if ev.text.startswith("/"):
            out = self._handle_command(ev, key, adapter)
            if out is not None:
                self.stats["commands"] += 1
                return out

        # 4) 会话级互斥锁：同一会话同时只跑一轮，避免历史交错
        lock = self.locks.setdefault(key, threading.Lock())
        if not lock.acquire(blocking=False):
            self.stats["busy"] += 1
            adapter.send(ev.chat_id, "上一条还在处理中，请稍候。")
            return GatewayReply("busy", session_key=key, reply="上一条还在处理中，请稍候。")
        try:
            agent = self.agents.get(key)
            if agent is None:
                agent = self.make_agent(session_key=key, platform=ev.platform, home=self.home)
                self.agents[key] = agent
                self.session_ids[key] = agent.session_id
            reply = agent.chat(ev.text)
            adapter.send(ev.chat_id, reply)
            for mirror in self.mirror_to:
                if mirror != ev.platform and mirror in self.platforms:
                    self.platforms[mirror].send(ev.chat_id, f"[mirrored from {ev.platform}] {reply}")
            self.stats["replied"] += 1
            return GatewayReply("reply", session_key=key, reply=reply, session_id=agent.session_id,
                                detail={"history_len": len(agent.messages)})
        finally:
            lock.release()

    # ── 斜杠命令 ─────────────────────────────────────────────────────────
    def _handle_command(self, ev: MessageEvent, key: str, adapter: PlatformAdapter) -> GatewayReply | None:
        parts = ev.text.strip().split()
        cmd = parts[0].lower()
        if cmd in ("/new", "/reset"):
            self.agents.pop(key, None)
            self.session_ids.pop(key, None)
            text = "已开启新会话（旧会话仍保存在会话库中，可用 session_search 检索）。"
        elif cmd == "/status":
            agent = self.agents.get(key)
            n = len(agent.messages) if agent else 0
            text = f"session_key={key} session={self.session_ids.get(key, '-')} messages={n}"
        elif cmd == "/compress":
            agent = self.agents.get(key)
            text = agent.compress_now("hygiene") if agent else "当前会话还没有加载 agent。"
        elif cmd == "/help":
            text = "可用命令：/new /reset /status /compress /help"
        else:
            return None
        adapter.send(ev.chat_id, text)
        return GatewayReply("command", session_key=key, reply=text, detail={"command": cmd})