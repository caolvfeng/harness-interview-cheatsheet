"""IM 渠道适配：入站归一化、回复格式化、会话映射与分发。

真实源码锚点
------------
- 渠道实现：``internal/im/`` 下 wecom/feishu/wechat/dingtalk/qqbot/slack/telegram/
  mattermost/yunzhijia 九个适配器；消息类型见 ``internal/im/types.go``。
- 渠道消息回链到 web/api 会话，见 ``internal/types/message.go`` 的 ``Channel`` 字段。

mini 简化点
-----------
- 不做真实 webhook / 事件解密；入站 payload 归一化为统一 :class:`InboundMessage`。
- 回复按渠道风格：Markdown / 纯文本 / 卡片；Router 把消息映射到 RagService 会话。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .errors import ValidationError

#: 9 个 IM 渠道（与 ``internal/im/`` 目录一一对应）。
CHANNELS: tuple[str, ...] = (
    "wecom", "feishu", "wechat", "dingtalk", "qqbot",
    "slack", "telegram", "mattermost", "yunzhijia",
)


@dataclass
class InboundMessage:
    """归一化后的入站消息。"""

    channel: str
    user_id: str
    text: str
    raw: Dict[str, Any] = field(default_factory=dict)


class ChannelAdapter:
    """单渠道适配器：payload 归一化 + 回复格式化。"""

    def __init__(self, kind: str, style: str = "markdown") -> None:
        if kind not in CHANNELS:
            raise ValidationError(f"unknown channel: {kind}")
        self.kind = kind
        self.style = style

    def normalize_inbound(self, payload: Dict[str, Any]) -> InboundMessage:
        """把各渠道原始事件体归一化为 InboundMessage。"""
        text = str(payload.get("text") or payload.get("content") or "")
        user_id = str(payload.get("user_id") or payload.get("open_id") or "unknown")
        return InboundMessage(channel=self.kind, user_id=user_id, text=text, raw=payload)

    def format_reply(self, answer: str, citations: List[Dict[str, Any]]) -> str:
        """按渠道风格拼回复。"""
        if self.style == "plain":
            citation = " ".join(f"[#{c['index']}]" for c in citations)
            return f"{answer} {citation}".strip()
        if self.style == "card":
            lines = [f"**{answer}**"]
            for c in citations:
                lines.append(f"- [{c['index']}] {c['chunk_id']}")
            return "\n".join(lines)
        citation = "\n".join(f"[{c['index']}] {c['kb_id']} / {c['chunk_id']}" for c in citations)
        return f"{answer}\n\n引用：\n{citation}" if citation else answer


class ChannelRouter:
    """渠道路由：维护渠道+用户到 RagService 会话的映射，分发问答。"""

    def __init__(self, rag_service: Any, agent: Any = None) -> None:
        self.rag_service = rag_service
        self.agent = agent
        self._adapters: Dict[str, ChannelAdapter] = {}
        self._session_map: Dict[tuple[str, str], str] = {}

    def register(self, adapter: ChannelAdapter) -> None:
        self._adapters[adapter.kind] = adapter

    def dispatch(self, tenant_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        channel = str(payload.get("channel", ""))
        adapter = self._adapters.get(channel)
        if adapter is None:
            raise ValidationError(f"no adapter registered for channel {channel}")
        inbound = adapter.normalize_inbound(payload)

        map_key = (inbound.channel, inbound.user_id)
        session_id = self._session_map.get(map_key)
        if session_id is None:
            session = self.rag_service.create_session(tenant_id, inbound.user_id, kb_ids=[])
            session_id = session.id
            self._session_map[map_key] = session_id

        result = self.rag_service.ask(tenant_id, session_id, inbound.text)
        reply = adapter.format_reply(result["answer"], result["citations"])
        return {"channel": inbound.channel, "reply": reply, "citations": result["citations"]}
